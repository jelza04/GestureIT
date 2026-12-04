"""Spotify "Now Playing" tile: current track, and the one-time login."""
import os
import threading
import time

from fastapi import APIRouter, HTTPException

from ..services.state import controller

router = APIRouter(prefix="/api/spotify", tags=["spotify"])

_cache = {"at": 0.0, "data": None}
_cache_lock = threading.Lock()
CACHE_S = 2.0     # several open tabs share one Spotify call


def _client_or_reason():
    if not os.getenv("SPOTIPY_CLIENT_ID") or not os.getenv("SPOTIPY_CLIENT_SECRET"):
        return None, "not_configured"
    try:
        sp = controller.get_spotify()
    except Exception as e:
        return None, f"error: {e}"
    if not sp.is_authorized():
        return None, "not_connected"
    return sp, None


@router.get("/now-playing")
def now_playing():
    sp, reason = _client_or_reason()
    if sp is None:
        return {"available": False, "reason": reason}
    with _cache_lock:
        if time.monotonic() - _cache["at"] < CACHE_S and _cache["data"] is not None:
            return _cache["data"]
        try:
            data = {"available": True, **sp.now_playing()}
        except Exception as e:
            data = {"available": False, "reason": f"error: {e}"}
        _cache.update(at=time.monotonic(), data=data)
        return data


@router.post("/connect")
def connect():
    """Opens Spotify's consent page in the browser and waits until you approve it."""
    if not os.getenv("SPOTIPY_CLIENT_ID") or not os.getenv("SPOTIPY_CLIENT_SECRET"):
        raise HTTPException(400, "Set SPOTIPY_CLIENT_ID and SPOTIPY_CLIENT_SECRET before starting the backend.")
    try:
        sp = controller.get_spotify()
        if not sp.is_authorized():
            sp.authorize()
    except Exception as e:
        raise HTTPException(500, f"Spotify login failed: {e}")
    _cache["at"] = 0.0
    return {"ok": True}
