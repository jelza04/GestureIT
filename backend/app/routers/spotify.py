"""Spotify "Now Playing" tile: current track, and the one-time login."""
import os
import threading
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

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


@router.post("/control/{action}")
def control(action: str):
    """Tile buttons: talk to Spotify directly so commands can't land in another app.
    Falls back to OS media keys if the API refuses (it needs Spotify Premium)."""
    action = action.upper()
    if action not in ("PLAY_PAUSE", "NEXT", "PREVIOUS"):
        raise HTTPException(400, "Use PLAY_PAUSE, NEXT or PREVIOUS")
    sp, reason = _client_or_reason()
    via, note = "media_keys", None
    if sp is not None:
        try:
            {"PLAY_PAUSE": sp.play_pause, "NEXT": sp.next, "PREVIOUS": sp.previous}[action]()
            via = "spotify_api"
        except Exception as e:
            msg = str(e)
            note = ("Spotify API control needs Premium - used media keys instead."
                    if "PREMIUM" in msg.upper() or "403" in msg else f"Spotify API failed ({msg[:120]}) - used media keys.")
    if via == "media_keys":
        controller.perform(action)
    _cache["at"] = 0.0          # next poll fetches fresh state
    return {"ok": True, "via": via, "note": note}


@router.post("/connect")
def connect():
    """Opens Spotify's consent page in the browser and waits until you approve it."""
    if not os.getenv("SPOTIPY_CLIENT_ID") or not os.getenv("SPOTIPY_CLIENT_SECRET"):
        raise HTTPException(400, "Set SPOTIPY_CLIENT_ID and SPOTIPY_CLIENT_SECRET before starting the backend.")
    try:
        sp = controller.get_spotify()
        if sp.is_authorized():
            return {"ok": True}
        if sp.web_login:                      # Docker: the dashboard opens this URL itself
            return {"ok": False, "login_url": sp.login_url()}
        sp.authorize()
    except Exception as e:
        raise HTTPException(500, f"Spotify login failed: {e}")
    _cache["at"] = 0.0
    return {"ok": True}


@router.get("/callback")
def callback(code: str | None = None, error: str | None = None):
    """Spotify sends the browser back here after the user approves (web login / Docker)."""
    if error or not code:
        return RedirectResponse(f"/?spotify_error={error or 'no_code'}")
    try:
        controller.get_spotify().finish_login(code)
    except Exception as e:
        return RedirectResponse(f"/?spotify_error={type(e).__name__}")
    _cache["at"] = 0.0
    return RedirectResponse("/")
