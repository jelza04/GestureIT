"""Central paths and constants for the backend."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
DATA_DIR = BASE_DIR / "data"                                # SQLite DB lives here
CAPTURE_DIR = DATA_DIR / "captures"                         # saved input/output images
MODEL_DIR = BASE_DIR / "models"
MODEL_PATH = MODEL_DIR / "hand_landmarker.task"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/latest/hand_landmarker.task")
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"       # optional built frontend

DB_URL = f"sqlite:///{DATA_DIR / 'gesture_controller.db'}"

# Discrete actions the system can perform
ACTIONS = ("PLAY_PAUSE", "NEXT", "PREVIOUS", "MUTE")

for _d in (DATA_DIR, CAPTURE_DIR, MODEL_DIR):
    _d.mkdir(parents=True, exist_ok=True)
