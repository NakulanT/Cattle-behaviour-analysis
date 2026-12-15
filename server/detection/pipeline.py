"""Per-frame detection pipeline used by the API server.

1. The behaviour model finds every cow in the frame and labels it
   (lying down / standing / eating).
2. Each cow is cropped and passed to the sticker model, which finds the
   coloured/shaped sticker on the cow; ``static/class.json`` maps the sticker
   class to a cow name.
3. If the cow's bounding box touches the zone drawn by the user (for example
   the feeding area), the behaviour is recorded as "Eating".
"""

import json
import os
from collections import defaultdict

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from config import BEHAVIOUR_MODEL_PATH, CLASS_MAP_PATH, SHAPE_MODEL_PATH
from detection.zone import is_inside_coordinates

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["KMP_INIT_AT_FORK"] = "FALSE"

# Set up YOLO models
behaviour_model = YOLO(str(BEHAVIOUR_MODEL_PATH))
shape_model = YOLO(str(SHAPE_MODEL_PATH))

# Class ids of the behaviour model
behaviours = {0: "Lying down", 2: "Eating", 1: "Standing"}

# Sticker class id -> cow name
with open(CLASS_MAP_PATH, "r") as file:
    class_map = json.load(file)


def check_cuda():
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


device = check_cuda()


def distance_to_center(x1, y1, x2, y2, img_center):
    box_center_x = (x1 + x2) / 2
    box_center_y = (y1 + y2) / 2
    return np.sqrt((box_center_x - img_center[0]) ** 2 + (box_center_y - img_center[1]) ** 2)


def shape_finder(detected_area, x_offset, y_offset, original_size):
    """Run the sticker model on a cropped cow and return the sticker class.

    If several stickers are found, keep the one closest to the centre of the crop.
    """
    shape_model_results = shape_model.predict(detected_area)
    boxes = shape_model_results[0].boxes.xyxy.cpu().numpy()
    class_ids = shape_model_results[0].boxes.cls.cpu().numpy()
    predicted_classes = [shape_model_results[0].names[int(class_id)] for class_id in class_ids]

    img_center = (detected_area.shape[1] / 2, detected_area.shape[0] / 2)

    if len(boxes) > 1:
        distances = [distance_to_center(*box, img_center) for box in boxes]
        min_index = np.argmin(distances)
        boxes = [boxes[min_index]]
        predicted_classes = [predicted_classes[min_index]]

    return predicted_classes


def display_cropped_images(result):
    """Crop every detected cow out of the frame."""
    detected_areas = []
    for behavior_box in result.boxes:
        x1, y1, x2, y2 = map(int, behavior_box.xyxy[0])
        detected_area = result.orig_img[y1:y2, x1:x2]
        detected_areas.append((detected_area, x1, y1, behavior_box.cls))

    return detected_areas


def draw_bounding_boxes(result, image_path, coordinates, output_dir):
    """Draw behaviour boxes and the zone on the frame and save it to ``output_dir``."""
    img = cv2.imread(image_path)

    colors = {
        "Lying down": (255, 0, 0),
        "Eating": (0, 255, 0),
        "Standing": (0, 0, 255),
        "Unknown": (255, 255, 255),
    }

    # Draw behavior bounding boxes
    for behavior_box in result.boxes:
        x1, y1, x2, y2 = map(int, behavior_box.xyxy[0])
        behavior_class_id = int(behavior_box.cls.item())
        behavior_name = behaviours.get(behavior_class_id, "Unknown")

        color = colors.get(behavior_name, (255, 255, 255))
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
        cv2.putText(img, behavior_name, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)

    # Draw the quadrilateral for coordinates
    quad_points = [
        (int(coordinates["topLeft"]["x"]), int(coordinates["topLeft"]["y"])),
        (int(coordinates["topRight"]["x"]), int(coordinates["topRight"]["y"])),
        (int(coordinates["bottomRight"]["x"]), int(coordinates["bottomRight"]["y"])),
        (int(coordinates["bottomLeft"]["x"]), int(coordinates["bottomLeft"]["y"])),
    ]

    # Draw the quadrilateral (line connecting the points)
    quad_color = (0, 255, 255)  # Yellow color for the quadrilateral
    cv2.polylines(img, [np.array(quad_points)], isClosed=True, color=quad_color, thickness=2)

    boxed_image_path = os.path.join(output_dir, "boxed_" + os.path.basename(image_path))
    cv2.imwrite(boxed_image_path, img)

    return boxed_image_path


def process_image(image_path, coordinates, output_dir):
    """Detect, identify and zone-check every cow in one frame.

    Returns a list of ``{cow_name: behaviour}`` dicts and the path of the
    annotated frame.
    """
    print("COORDINATES:", coordinates)
    results = []
    behaviour_count = defaultdict(int)

    # Perform detection using the behavior model
    detection_model_result = behaviour_model.predict(image_path, conf=0.45)

    for result in detection_model_result:
        # Get cropped images for detected objects
        cropped_images = display_cropped_images(result)

        for detected_area, x_offset, y_offset, behavior_class_id in cropped_images:
            # Identify the shape of the detected object
            shape_classes = shape_finder(detected_area, x_offset, y_offset, result.orig_img.shape)
            behavior_name = behaviours.get(int(behavior_class_id.item()), "Unknown")

            # Define the bounding box coordinates
            x1, y1, x2, y2 = (
                x_offset,
                y_offset,
                x_offset + detected_area.shape[1],
                y_offset + detected_area.shape[0],
            )

            # Check if the bounding box is inside the defined zone
            if is_inside_coordinates(x1, y1, x2, y2, coordinates):
                # Set behavior to 'Eating' if inside coordinates
                if shape_classes:
                    result_str = {class_map[shape_classes[0]]: "Eating"}
                else:
                    result_str = {"Unknown": "Eating"}

                behaviour_count["Eating"] += 1

            elif shape_classes:
                # Use the detected behavior if not inside the zone
                result_str = {class_map[shape_classes[0]]: behavior_name}
                behaviour_count[behavior_name] += 1
            else:
                # Handle unknown cases
                result_str = {"Unknown": behavior_name}

            results.append(result_str)

    # Draw bounding boxes on the image
    print(result)
    boxed_image_path = draw_bounding_boxes(result, image_path, coordinates, output_dir)

    return results, boxed_image_path
