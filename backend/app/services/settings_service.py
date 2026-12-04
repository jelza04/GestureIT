"""Read/write the single settings row and convert it to a GestureConfig."""
from sqlalchemy.orm import Session

from ..models import AppSettings
from ..vision.gestures import GestureConfig

GESTURE_FIELDS = ("hold_s", "cooldown_s", "still_tol", "swipe_window_s", "swipe_min_dx",
                  "swipe_max_dy", "pinch_min", "pinch_max", "vol_alpha")
ALL_FIELDS = GESTURE_FIELDS + ("camera_index", "backend", "control_enabled", "save_images")


def get_settings(db: Session) -> AppSettings:
    s = db.get(AppSettings, 1)
    if s is None:
        defaults = GestureConfig()
        s = AppSettings(id=1, camera_index=0, backend="media_keys", control_enabled=True,
                        save_images=True, **{f: getattr(defaults, f) for f in GESTURE_FIELDS})
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


def settings_to_dict(s: AppSettings) -> dict:
    return {f: getattr(s, f) for f in ALL_FIELDS}


def to_gesture_config(s: AppSettings) -> GestureConfig:
    return GestureConfig(**{f: getattr(s, f) for f in GESTURE_FIELDS})
