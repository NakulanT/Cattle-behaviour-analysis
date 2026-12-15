"""Central configuration for the server.

Every setting can be overridden with an environment variable (or a line in
``server/.env``). Relative paths are resolved against the ``server/`` folder,
so the server behaves the same no matter which directory it is started from.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is optional
    load_dotenv = None

SERVER_DIR = Path(__file__).resolve().parent

if load_dotenv is not None:
    load_dotenv(SERVER_DIR / ".env")


def _path(env_name, default):
    """Read a path from the environment, falling back to ``default``."""
    path = Path(os.getenv(env_name) or default).expanduser()
    return path if path.is_absolute() else SERVER_DIR / path


def _bool(env_name, default):
    return os.getenv(env_name, str(default)).strip().lower() in ("1", "true", "yes", "on")


# Flask
HOST = os.getenv("FLASK_HOST", "127.0.0.1")
PORT = int(os.getenv("FLASK_PORT", "5000"))
DEBUG = _bool("FLASK_DEBUG", True)

# YOLOv8 model weights (download them from the GitHub Releases page)
MODELS_DIR = _path("MODELS_DIR", "models")
# Behaviour model used by the API server (server.py)
BEHAVIOUR_MODEL_PATH = _path("BEHAVIOUR_MODEL_PATH", MODELS_DIR / "newly_trained_behaviour.pt")
# Earlier behaviour model used by legacy/app.py and the scripts/ folder
LEGACY_BEHAVIOUR_MODEL_PATH = _path(
    "LEGACY_BEHAVIOUR_MODEL_PATH", MODELS_DIR / "behaviour_detection_model.pt"
)
# Sticker (shape + colour) identification model
SHAPE_MODEL_PATH = _path("SHAPE_MODEL_PATH", MODELS_DIR / "shape_detection_model.pt")

# Static files served by Flask
STATIC_DIR = SERVER_DIR / "static"
CLASS_MAP_PATH = STATIC_DIR / "class.json"  # sticker class id -> cow name
SAMPLE_IMAGE_PATH = STATIC_DIR / "sampleImage.png"

# Data
# Daily behaviour summaries (one CSV per day, YYYY-MM-DD.csv) read by the dashboard APIs
DATA_DIR = _path("DATA_DIR", "data/cattle_behavior_data")
# Frame-level sample logs (YY_M_D.csv) read by /get_csv_data and the legacy dashboard
FRAME_DB_DIR = _path("FRAME_DB_DIR", "data/db")
# Where the video pipeline writes its per-run CSV results
OUTPUT_DIR = _path("OUTPUT_DIR", "outputs")
# Sample video used by scripts/detect_video.py
SAMPLE_VIDEO_PATH = _path("SAMPLE_VIDEO_PATH", "data/sampleVideo.mp4")

# Name of the camera / field written next to every detection in the results CSV
CAMERA_FIELD = os.getenv("CAMERA_FIELD", "Field A")
