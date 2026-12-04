"""Background thread: webcam -> MediaPipe -> gesture engine -> media command.

The thread owns the webcam. The API reads from it:
  latest_jpeg()  -> annotated frame for the MJPEG live stream
  get_status()   -> live numbers pushed to the dashboard over WebSocket
  snapshot()     -> current (input, output) frame pair for manual capture
"""
import platform
import threading
import time
from collections import deque

import cv2

from ..vision.drawing import draw_hand, draw_live_hud
from ..vision.gestures import GestureConfig, GestureEngine
from ..vision.landmarker import create_landmarker, to_mp_image
from ..vision.media import MediaController
from .event_store import save_event

VOL_MIN_CHANGE = 2.0        # push volume to the OS only when it moves >= 2 %
VOL_PUSH_EVERY_S = 0.08


def open_camera(index: int):
    if platform.system() == "Windows":
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)   # opens much faster on Windows
    else:
        cap = cv2.VideoCapture(index)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
    return cap


class CameraWorker:
    def __init__(self, controller: MediaController):
        self.controller = controller
        self.cfg = GestureConfig()
        self.control_enabled = True
        self.save_images = True
        self.engine: GestureEngine | None = None
        self.session_id: int | None = None

        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._jpeg: bytes | None = None
        self._raw = None
        self._annotated = None
        self._status = {"running": False, "error": None}
        self._event_seq = 0
        self.recent_events: deque = deque(maxlen=50)   # (seq, event_dict)

    # ---------------------------------------------------------------- control
    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def apply_settings(self, s):
        from .settings_service import to_gesture_config
        self.cfg = to_gesture_config(s)
        if self.engine:
            self.engine.cfg = self.cfg
        self.control_enabled = s.control_enabled
        self.save_images = s.save_images
        self.controller.set_backend(s.backend)

    def start(self, camera_index: int, session_id: int | None):
        if self.running:
            return
        self.session_id = session_id
        self._stop.clear()
        self._status = {"running": True, "error": None, "camera_index": camera_index}
        self._thread = threading.Thread(target=self._loop, args=(camera_index,), daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)
        self._thread = None
        with self._lock:
            self._jpeg = None

    # ---------------------------------------------------------------- readers
    def latest_jpeg(self):
        with self._lock:
            return self._jpeg

    def snapshot(self):
        with self._lock:
            if self._raw is None:
                return None, None
            return self._raw.copy(), self._annotated.copy()

    def get_status(self) -> dict:
        with self._lock:
            st = dict(self._status)
        st["running"] = self.running
        st["control_enabled"] = self.control_enabled
        st["backend"] = self.controller.backend
        st["media_error"] = self.controller.last_error
        st["session_id"] = self.session_id if self.running else None
        return st

    def events_since(self, seq: int):
        return [(s, e) for s, e in list(self.recent_events) if s > seq]

    def push_event(self, ev: dict):
        self._event_seq += 1
        self.recent_events.append((self._event_seq, ev))

    # ---------------------------------------------------------------- loop
    def _set_error(self, msg):
        with self._lock:
            self._status.update(error=msg)
        print(f"[camera] {msg}")

    def _record(self, gesture, action, value, raw, annotated, fingers):
        try:
            ev = save_event(source="live", gesture=gesture, action=action, value=value, fingers=fingers,
                            raw=raw, annotated=annotated, session_id=self.session_id,
                            save_images=self.save_images)
            self.push_event(ev)
        except Exception as e:
            print(f"[camera] could not save event: {e}")

    def _loop(self, camera_index: int):
        try:
            landmarker = create_landmarker("video")
        except Exception as e:
            self._set_error(f"Could not load hand model: {e}")
            return
        cap = open_camera(camera_index)
        if not cap.isOpened():
            self._set_error(f"Could not open webcam {camera_index}. Try another camera index.")
            landmarker.close()
            return

        engine = self.engine = GestureEngine(self.cfg)
        t0, last_ts = time.monotonic(), -1
        last_action, last_action_t = None, 0.0
        pushed_vol, last_vol_push = None, 0.0
        pinch_snapshot = None             # (raw, annotated, volume, fingers) while pinching
        fps, prev = 0.0, time.monotonic()
        fails = 0

        try:
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    fails += 1
                    if fails > 30:
                        self._set_error("Webcam stopped sending frames.")
                        break
                    time.sleep(0.02)
                    continue
                fails = 0
                frame = cv2.flip(frame, 1)              # mirror: feels natural to the user
                raw = frame.copy()                      # INPUT image (untouched)
                now = time.monotonic()
                ts = max(int((now - t0) * 1000), last_ts + 1)   # must strictly increase
                last_ts = ts

                result = landmarker.detect_for_video(to_mp_image(frame), ts)
                pts, actions, vol_now = None, [], None
                if result.hand_landmarks:
                    lm = result.hand_landmarks[0]
                    pts = draw_hand(frame, lm)
                    for action, value, trigger in engine.update(lm, now):
                        if action == "VOLUME":
                            vol_now = value
                        else:
                            actions.append((action, trigger))
                else:
                    engine.reset()

                # --- perform commands
                if vol_now is not None and self.control_enabled and \
                        (pushed_vol is None or abs(vol_now - pushed_vol) >= VOL_MIN_CHANGE) and \
                        now - last_vol_push >= VOL_PUSH_EVERY_S:
                    self.controller.set_volume(vol_now)
                    pushed_vol, last_vol_push = vol_now, now
                for action, _ in actions:
                    last_action, last_action_t = action, now
                    if self.control_enabled:
                        self.controller.perform(action)

                # --- draw OUTPUT image
                dt = now - prev
                prev = now
                fps = 0.9 * fps + 0.1 * (1.0 / dt) if dt > 0 else fps
                draw_live_hud(frame, engine, engine.volume, last_action, now - last_action_t, fps, pts,
                              paused_control=not self.control_enabled)

                # --- log to DB with the input/output pair
                for action, trigger in actions:
                    self._record(trigger, action, None, raw, frame, engine.fingers)
                if vol_now is not None:
                    pinch_snapshot = (raw, frame.copy(), vol_now, engine.fingers)
                elif pinch_snapshot is not None:          # pinch released -> log final volume
                    r, a, v, f = pinch_snapshot
                    self._record("PINCH", "VOLUME", round(v, 1), r, a, f)
                    pinch_snapshot = None

                ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                with self._lock:
                    if ok:
                        self._jpeg = buf.tobytes()
                    self._raw, self._annotated = raw, frame
                    self._status.update(
                        error=None, fps=round(fps, 1), hand_detected=pts is not None,
                        gesture=engine.gesture, fingers=engine.fingers,
                        hold_progress=round(engine.hold_progress, 2),
                        volume=round(engine.volume, 1) if engine.volume is not None else None,
                        last_action=last_action,
                        last_action_age=round(now - last_action_t, 1) if last_action else None,
                        cooldown_remaining=round(engine.cooldown_remaining(now), 2),
                    )
        finally:
            cap.release()
            landmarker.close()
            self.engine = None
            with self._lock:
                self._raw = self._annotated = None
