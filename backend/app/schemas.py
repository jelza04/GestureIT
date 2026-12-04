"""Pydantic request/response models."""
from typing import Literal

from pydantic import BaseModel, Field


class StartIn(BaseModel):
    camera_index: int | None = Field(default=None, ge=0, le=10)


class SettingsIn(BaseModel):
    """All fields optional so the frontend can send a partial update."""
    hold_s: float | None = Field(default=None, ge=0.1, le=3.0)
    cooldown_s: float | None = Field(default=None, ge=0.2, le=5.0)
    still_tol: float | None = Field(default=None, ge=0.01, le=0.3)
    swipe_window_s: float | None = Field(default=None, ge=0.1, le=1.5)
    swipe_min_dx: float | None = Field(default=None, ge=0.05, le=0.8)
    swipe_max_dy: float | None = Field(default=None, ge=0.02, le=0.5)
    pinch_min: float | None = Field(default=None, ge=0.0, le=1.0)
    pinch_max: float | None = Field(default=None, ge=0.3, le=3.0)
    vol_alpha: float | None = Field(default=None, ge=0.05, le=1.0)
    camera_index: int | None = Field(default=None, ge=0, le=10)
    backend: Literal["media_keys", "spotify"] | None = None
    control_enabled: bool | None = None
    save_images: bool | None = None


def event_to_dict(e) -> dict:
    """Serialise a GestureEvent row, turning stored file paths into URLs."""
    return {
        "id": e.id,
        "session_id": e.session_id,
        "created_at": e.created_at.isoformat(timespec="seconds"),
        "source": e.source,
        "gesture": e.gesture,
        "action": e.action,
        "value": round(e.value, 1) if e.value is not None else None,
        "fingers": e.fingers,
        "explanation": e.explanation,
        "input_url": f"/captures/{e.input_image}" if e.input_image else None,
        "output_url": f"/captures/{e.output_image}" if e.output_image else None,
    }


class VolumeIn(BaseModel):
    volume: float | None = Field(None, ge=0, le=100)
    muted: bool | None = None
