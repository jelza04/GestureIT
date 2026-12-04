"""Calibration + preference settings, stored in the database."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import SettingsIn
from ..services.settings_service import get_settings, settings_to_dict
from ..services.state import worker

router = APIRouter(prefix="/api", tags=["settings"])


@router.get("/settings")
def read_settings(db: Session = Depends(get_db)):
    return settings_to_dict(get_settings(db))


@router.put("/settings")
def update_settings(body: SettingsIn, db: Session = Depends(get_db)):
    s = get_settings(db)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(s, k, v)
    if s.pinch_max <= s.pinch_min:
        raise HTTPException(400, "pinch_max must be greater than pinch_min")
    db.commit()
    worker.apply_settings(s)          # takes effect immediately, even while running
    return settings_to_dict(s)
