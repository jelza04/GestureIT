"""Saves input/output image pairs to disk and the event row to the database."""
from datetime import datetime

import cv2

from ..config import CAPTURE_DIR
from ..database import SessionLocal
from ..models import GestureEvent
from ..schemas import event_to_dict


def _write(img, rel_path: str) -> str:
    path = CAPTURE_DIR / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return rel_path


def save_event(*, source: str, gesture: str, action: str, value=None, fingers=None,
               explanation=None, raw=None, annotated=None, session_id=None,
               save_images: bool = True) -> dict:
    """raw = the input image (camera frame / uploaded photo, untouched)
    annotated = the output image (landmarks + gesture + action drawn on it)"""
    now = datetime.now()
    stem = f"{now:%Y%m%d}/{now:%H%M%S_%f}_{source}_{action.lower()}"
    in_path = out_path = None
    if save_images and raw is not None:
        in_path = _write(raw, f"{stem}_input.jpg")
    if save_images and annotated is not None:
        out_path = _write(annotated, f"{stem}_output.jpg")

    with SessionLocal() as db:
        ev = GestureEvent(session_id=session_id, created_at=now, source=source, gesture=gesture,
                          action=action, value=value, fingers=fingers, explanation=explanation,
                          input_image=in_path, output_image=out_path)
        db.add(ev)
        db.commit()
        db.refresh(ev)
        return event_to_dict(ev)


def delete_event_files(ev: GestureEvent):
    for rel in (ev.input_image, ev.output_image):
        if rel:
            (CAPTURE_DIR / rel).unlink(missing_ok=True)
