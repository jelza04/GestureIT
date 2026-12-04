"""Image mode: upload a still photo of a hand -> get the annotated output image.

Gives repeatable input/output pairs for testing and for the user manual,
independent of the webcam."""
import threading
import time

import cv2
import numpy as np
from fastapi import APIRouter, File, HTTPException, UploadFile

from ..services.event_store import save_event
from ..services.state import worker
from ..vision.drawing import draw_analysis, draw_hand, draw_no_hand
from ..vision.gestures import analyze_static
from ..vision.landmarker import create_landmarker, to_mp_image

router = APIRouter(prefix="/api", tags=["image analysis"])

_landmarker = None
_lock = threading.Lock()
MAX_SIDE = 1280


def _get_landmarker():
    global _landmarker
    if _landmarker is None:
        _landmarker = create_landmarker("image")
    return _landmarker


@router.post("/analyze")
async def analyze(file: UploadFile = File(...), mirror: bool = False):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "Please upload an image file (JPG or PNG)")
    data = await file.read()
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Could not read the image")

    h, w = img.shape[:2]                       # keep processing fast on huge photos
    if max(h, w) > MAX_SIDE:
        k = MAX_SIDE / max(h, w)
        img = cv2.resize(img, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
    if mirror:
        img = cv2.flip(img, 1)

    raw = img.copy()                           # INPUT image
    out = img.copy()                           # becomes the OUTPUT image
    t = time.perf_counter()
    with _lock:
        result = _get_landmarker().detect(to_mp_image(img))
    ms = (time.perf_counter() - t) * 1000

    if result.hand_landmarks:
        lm = result.hand_landmarks[0]
        info = analyze_static(lm, worker.cfg)
        pts = draw_hand(out, lm, label_ids=True)
        draw_analysis(out, pts, info)
        landmarks = [{"id": i, "x": round(p.x, 4), "y": round(p.y, 4)} for i, p in enumerate(lm)]
        score = result.handedness[0][0].score if result.handedness else None
    else:
        info = {"fingers": None, "gesture": "NONE", "action": "NONE", "value": None,
                "explanation": "No hand detected - the model found no hand landmarks in this image."}
        draw_no_hand(out)
        landmarks, score = [], None

    ev = save_event(source="upload", gesture=info["gesture"], action=info["action"], value=info["value"],
                    fingers=info["fingers"], explanation=info["explanation"], raw=raw, annotated=out)
    return {**ev, "hand_detected": bool(landmarks), "detection_confidence": round(score, 3) if score else None,
            "processing_ms": round(ms, 1), "image_size": [out.shape[1], out.shape[0]], "landmarks": landmarks}
