"""Loads the MediaPipe Hand Landmarker model (downloaded on first run)."""
import urllib.request

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision

from ..config import MODEL_PATH, MODEL_URL


def ensure_model() -> str:
    if not MODEL_PATH.exists():
        print("[vision] downloading hand_landmarker.task (~8 MB) ...")
        tmp = MODEL_PATH.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.replace(MODEL_PATH)
    return str(MODEL_PATH)


def create_landmarker(mode: str = "video", num_hands: int = 1):
    """mode='video' for the webcam stream (uses temporal tracking),
    mode='image' for single uploaded photos."""
    running_mode = vision.RunningMode.VIDEO if mode == "video" else vision.RunningMode.IMAGE
    return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp_tasks.BaseOptions(model_asset_path=ensure_model()),
        running_mode=running_mode,
        num_hands=num_hands,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.5,
    ))


def to_mp_image(frame_bgr):
    """OpenCV gives BGR; MediaPipe expects RGB."""
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
