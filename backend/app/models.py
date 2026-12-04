"""Database tables.

sessions        - one row per Start -> Stop of live webcam control
gesture_events  - every recognised gesture/action, with paths to its
                  input image (raw frame) and output image (annotated frame)
settings        - a single row holding the user's calibration + preferences
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class ControlSession(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    camera_index: Mapped[int] = mapped_column(Integer, default=0)

    events: Mapped[list["GestureEvent"]] = relationship(back_populates="session")


class GestureEvent(Base):
    __tablename__ = "gesture_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("sessions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)
    source: Mapped[str] = mapped_column(String(16))          # live | upload | manual
    gesture: Mapped[str] = mapped_column(String(32))         # OPEN_PALM, SWIPE_RIGHT, PINCH ...
    action: Mapped[str] = mapped_column(String(32))          # PLAY_PAUSE, NEXT, VOLUME, NONE ...
    value: Mapped[float | None] = mapped_column(Float, nullable=True)   # volume % for VOLUME
    fingers: Mapped[str | None] = mapped_column(String(5), nullable=True)  # e.g. "11000"
    explanation: Mapped[str | None] = mapped_column(String(300), nullable=True)
    input_image: Mapped[str | None] = mapped_column(String(255), nullable=True)
    output_image: Mapped[str | None] = mapped_column(String(255), nullable=True)

    session: Mapped[ControlSession | None] = relationship(back_populates="events")


class AppSettings(Base):
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    # gesture calibration
    hold_s: Mapped[float] = mapped_column(Float, default=0.5)
    cooldown_s: Mapped[float] = mapped_column(Float, default=1.2)
    still_tol: Mapped[float] = mapped_column(Float, default=0.06)
    swipe_window_s: Mapped[float] = mapped_column(Float, default=0.35)
    swipe_min_dx: Mapped[float] = mapped_column(Float, default=0.22)
    swipe_max_dy: Mapped[float] = mapped_column(Float, default=0.12)
    pinch_min: Mapped[float] = mapped_column(Float, default=0.20)
    pinch_max: Mapped[float] = mapped_column(Float, default=1.20)
    vol_alpha: Mapped[float] = mapped_column(Float, default=0.35)
    # preferences
    camera_index: Mapped[int] = mapped_column(Integer, default=0)
    backend: Mapped[str] = mapped_column(String(16), default="media_keys")  # media_keys | spotify
    control_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    save_images: Mapped[bool] = mapped_column(Boolean, default=True)
