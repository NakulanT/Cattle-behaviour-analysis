"""Zone logic: is a detected cow inside the zone the user drew on the frame?"""

from shapely.geometry import Point, Polygon


def is_point_in_quad(px, py, quad_coords):
    """Check if a point (px, py) is inside the quadrilateral defined by quad_coords."""
    polygon = Polygon(
        [
            (quad_coords["topLeft"]["x"], quad_coords["topLeft"]["y"]),
            (quad_coords["topRight"]["x"], quad_coords["topRight"]["y"]),
            (quad_coords["bottomRight"]["x"], quad_coords["bottomRight"]["y"]),
            (quad_coords["bottomLeft"]["x"], quad_coords["bottomLeft"]["y"]),
        ]
    )

    point = Point(px, py)
    return polygon.contains(point)


def is_inside_coordinates(x1, y1, x2, y2, coordinates):
    """Check if any part of the bounding box is inside the specified quadrilateral coordinates."""
    print(x1, x2, y1, y2)
    print(coordinates)

    try:
        coordinates["topLeft"]
        coordinates["topRight"]
        coordinates["bottomLeft"]
        coordinates["bottomRight"]
    except KeyError as e:
        print(f"KeyError: Missing key {e} in coordinates.")
        return False

    # Bounding box corners
    box_coords = [(x1, y1), (x2, y1), (x1, y2), (x2, y2)]

    # Check if any corner of the bounding box is inside the quadrilateral
    for x, y in box_coords:
        if is_point_in_quad(x, y, coordinates):
            return True

    return False
