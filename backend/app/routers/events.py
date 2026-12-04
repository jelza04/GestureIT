"""Gesture history (with input/output images) and usage statistics."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ControlSession, GestureEvent
from ..schemas import event_to_dict
from ..services.event_store import delete_event_files

router = APIRouter(prefix="/api", tags=["history"])


@router.get("/events")
def list_events(limit: int = Query(30, ge=1, le=200), offset: int = Query(0, ge=0),
                source: str | None = None, action: str | None = None, db: Session = Depends(get_db)):
    q = select(GestureEvent).order_by(GestureEvent.id.desc())
    if source:
        q = q.where(GestureEvent.source == source)
    if action:
        q = q.where(GestureEvent.action == action.upper())
    rows = db.scalars(q.offset(offset).limit(limit)).all()
    return [event_to_dict(e) for e in rows]


@router.delete("/events/{event_id}")
def delete_event(event_id: int, db: Session = Depends(get_db)):
    ev = db.get(GestureEvent, event_id)
    if not ev:
        raise HTTPException(404, "Event not found")
    delete_event_files(ev)
    db.delete(ev)
    db.commit()
    return {"ok": True}


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    by_action = dict(db.execute(select(GestureEvent.action, func.count()).group_by(GestureEvent.action)).all())
    by_source = dict(db.execute(select(GestureEvent.source, func.count()).group_by(GestureEvent.source)).all())
    by_gesture = dict(db.execute(select(GestureEvent.gesture, func.count())
                                 .where(GestureEvent.source == "live").group_by(GestureEvent.gesture)).all())
    sessions = db.scalars(select(ControlSession)).all()
    seconds = sum((s.ended_at - s.started_at).total_seconds() for s in sessions if s.ended_at)
    return {"total_events": sum(by_source.values()), "by_action": by_action, "by_source": by_source,
            "by_gesture": by_gesture, "sessions": len(sessions), "minutes_controlled": round(seconds / 60, 1)}
