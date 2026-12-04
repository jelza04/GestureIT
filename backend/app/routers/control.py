"""Live webcam control: start/stop, MJPEG stream, WebSocket status, capture."""
import asyncio
from datetime import datetime

import cv2
import numpy as np
from starlette.concurrency import run_in_threadpool

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import ACTIONS
from ..database import get_db
from ..models import ControlSession
from ..schemas import StartIn, VolumeIn
from ..services.event_store import save_event
from ..services.settings_service import get_settings
from ..services.state import controller, worker

router = APIRouter(prefix="/api", tags=["control"])
ws_router = APIRouter(tags=["realtime"])


@router.get("/status")
def status():
    return worker.get_status()


@router.post("/control/start")
def start(body: StartIn | None = None, db: Session = Depends(get_db)):
    if worker.running:
        return worker.get_status()
    s = get_settings(db)
    idx = body.camera_index if body and body.camera_index is not None else s.camera_index
    worker.apply_settings(s)
    sess = ControlSession(camera_index=idx)
    db.add(sess)
    db.commit()
    worker.start(idx, sess.id)
    return worker.get_status()


@router.post("/control/stop")
def stop(db: Session = Depends(get_db)):
    sid = worker.session_id
    worker.stop()
    if sid:
        sess = db.get(ControlSession, sid)
        if sess and sess.ended_at is None:
            sess.ended_at = datetime.now()
            db.commit()
    return worker.get_status()


@router.get("/stream")
async def stream():
    """MJPEG stream of the annotated (output) frames. Use as <img src="/api/stream">."""
    if not worker.running:
        raise HTTPException(409, "Camera is not running")

    async def frames():
        last = None
        while worker.running:
            jpg = worker.latest_jpeg()
            if jpg is not None and jpg is not last:
                last = jpg
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            await asyncio.sleep(0.03)

    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@router.post("/capture")
def capture():
    """Save the current input/output frame pair (for the report / user manual)."""
    raw, annotated = worker.snapshot()
    if raw is None:
        raise HTTPException(409, "Start the camera first")
    st = worker.get_status()
    ev = save_event(source="manual", gesture=st.get("gesture", "NONE"), action="CAPTURE",
                    fingers=st.get("fingers"), raw=raw, annotated=annotated,
                    session_id=worker.session_id, save_images=True)
    worker.push_event(ev)
    return ev


@router.post("/test-action/{action}")
def test_action(action: str):
    """Fire a media command without a gesture - checks the OS integration works."""
    action = action.upper()
    if action not in ACTIONS:
        raise HTTPException(400, f"Unknown action. Use one of {ACTIONS}")
    controller.perform(action)
    return {"ok": True, "action": action, "backend": controller.backend}


@router.get("/volume")
def get_volume():
    """System (speaker) volume and mute state."""
    return controller.volume.get()


@router.put("/volume")
def put_volume(body: VolumeIn):
    try:
        if body.volume is not None:
            controller.volume.set(body.volume)
        if body.muted is not None:
            controller.volume.set_mute(body.muted)
    except Exception as e:
        raise HTTPException(500, str(e))
    return controller.volume.get()


@ws_router.websocket("/ws/frames")
async def ws_frames(ws: WebSocket):
    """Browser camera mode (Docker): the dashboard sends each webcam frame as a JPEG,
    the backend runs the normal pipeline and replies with the output JPEG."""
    await ws.accept()
    try:
        while True:
            data = await ws.receive_bytes()
            frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                continue
            jpg = await run_in_threadpool(worker.feed_frame, frame)   # keep the event loop free
            await ws.send_bytes(jpg or b"")
    except (WebSocketDisconnect, RuntimeError):
        pass


@ws_router.websocket("/ws/status")
async def ws_status(ws: WebSocket):
    """Pushes live status ~7x per second plus any new gesture events."""
    await ws.accept()
    seq = worker._event_seq
    try:
        while True:
            new = worker.events_since(seq)
            if new:
                seq = new[-1][0]
            await ws.send_json({"status": worker.get_status(), "events": [e for _, e in new]})
            await asyncio.sleep(0.15)
    except (WebSocketDisconnect, RuntimeError):
        pass
