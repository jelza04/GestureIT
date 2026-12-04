"""Output layer: sends media commands to the OS (or the Spotify Web API)."""
import os
import platform
import shutil
import subprocess
import threading
import time

from ..metrics import COMMAND_ERRORS


class MediaKeys:
    """Global OS media keys - reach Spotify desktop and YouTube in any browser,
    even when those windows are not focused."""

    def __init__(self):
        self.error = None
        try:
            from pynput.keyboard import Controller, Key
            self.kb, self.Key = Controller(), Key
        except ImportError:      # Docker image: pynput is not installed on Linux
            self.kb, self.error = None, None
        except Exception as e:   # e.g. Linux without a display
            first_line = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
            self.kb, self.error = None, f"Media keys unavailable: {first_line}"

    def _tap(self, key):
        if self.kb is None:
            raise RuntimeError(self.error)
        self.kb.press(key)
        self.kb.release(key)

    def play_pause(self): self._tap(self.Key.media_play_pause)
    def next(self): self._tap(self.Key.media_next)
    def previous(self): self._tap(self.Key.media_previous)
    def mute(self): self._tap(self.Key.media_volume_mute)


class SystemVolume:
    """Sets absolute master volume 0-100 on Windows / macOS / Linux."""

    def __init__(self):
        self.os = platform.system()
        self._win = None
        self._linux_tool = (shutil.which("pactl") or shutil.which("amixer")) if self.os == "Linux" else None
        if self.os == "Windows":
            try:
                self._win = self._init_pycaw()
            except Exception as e:
                print(f"[volume] pycaw unavailable: {e}")

    @staticmethod
    def _init_pycaw():
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        speakers = AudioUtilities.GetSpeakers()
        if hasattr(speakers, "EndpointVolume"):          # newer pycaw
            return speakers.EndpointVolume
        from ctypes import POINTER, cast                 # older pycaw
        from comtypes import CLSCTX_ALL
        iface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(iface, POINTER(IAudioEndpointVolume))

    @property
    def available(self) -> bool:
        """False inside a container: there is no host sound device to control."""
        if self.os == "Windows":
            return self._win is not None
        if self.os == "Linux":
            return self._linux_tool is not None
        return True

    def get(self) -> dict:
        """Current master volume and mute state (Windows only; None elsewhere)."""
        if self.os == "Windows" and self._win is not None:
            return {"volume": round(self._win.GetMasterVolumeLevelScalar() * 100),
                    "muted": bool(self._win.GetMute())}
        return {"volume": None, "muted": None}

    def set_mute(self, muted: bool):
        if self.os == "Windows" and self._win is not None:
            self._win.SetMute(1 if muted else 0, None)
        else:
            raise RuntimeError("Mute control is only available on Windows")

    def set(self, pct: float):
        pct = int(round(min(max(pct, 0), 100)))
        if self.os == "Windows" and self._win is not None:
            self._win.SetMasterVolumeLevelScalar(pct / 100.0, None)
        elif self.os == "Darwin":
            subprocess.Popen(["osascript", "-e", f"set volume output volume {pct}"])
        elif self.os == "Linux":
            try:
                subprocess.Popen(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{pct}%"])
            except FileNotFoundError:
                subprocess.Popen(["amixer", "-q", "sset", "Master", f"{pct}%"])


class SpotifyAPI:
    """Optional. Needs Spotify Premium and env vars SPOTIPY_CLIENT_ID,
    SPOTIPY_CLIENT_SECRET, SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback"""

    def __init__(self):
        import spotipy
        from spotipy.oauth2 import SpotifyOAuth
        from spotipy.cache_handler import CacheFileHandler
        # SPOTIFY_CACHE_PATH lets Docker keep the login in its data volume
        cache = CacheFileHandler(cache_path=os.getenv("SPOTIFY_CACHE_PATH", ".cache"))
        self.auth = SpotifyOAuth(scope="user-modify-playback-state user-read-playback-state",
                                 cache_handler=cache, open_browser=False)
        self.sp = spotipy.Spotify(auth_manager=self.auth)
        self._last_vol_t = 0.0
        self._vol_before_mute = None

    @property
    def web_login(self) -> bool:
        """True when Spotify redirects back to this server (/api/spotify/callback), as in Docker.
        Otherwise spotipy's own helper on 127.0.0.1:8888 catches the redirect."""
        return (self.auth.redirect_uri or "").rstrip("/").endswith("/api/spotify/callback")

    def login_url(self) -> str:
        return self.auth.get_authorize_url()

    def finish_login(self, code: str):
        self.auth.get_access_token(code, as_dict=False, check_cache=False)

    def set_volume(self, pct: float):
        now = time.monotonic()
        if now - self._last_vol_t < 0.4:      # Spotify rate-limits; the next change catches up
            return
        self._last_vol_t = now
        self.sp.volume(int(round(min(max(pct, 0), 100))))

    def mute(self):
        """Toggle: volume 0, then back to the previous level."""
        if self._vol_before_mute is None:
            pb = self.sp.current_playback() or {}
            self._vol_before_mute = (pb.get("device") or {}).get("volume_percent") or 50
            self.sp.volume(0)
        else:
            self.sp.volume(self._vol_before_mute)
            self._vol_before_mute = None

    def is_authorized(self) -> bool:
        """True once a token is cached, so API calls won't stop to open a login page."""
        try:
            return self.auth.validate_token(self.auth.cache_handler.get_cached_token()) is not None
        except Exception:      # refresh rejected (revoked app, rotated secret...) -> log in again
            return False

    def authorize(self):
        """Native run: opens the Spotify consent page and waits for approval (first time only)."""
        code = self.auth.get_auth_response(open_browser=True)   # local helper on :8888 catches it
        self.auth.get_access_token(code, as_dict=False, check_cache=False)

    def now_playing(self) -> dict:
        pb = self.sp.current_playback()
        item = (pb or {}).get("item")
        if not item:
            return {"playing": False, "track": None}
        images = (item.get("album") or {}).get("images") or []
        return {
            "playing": bool(pb.get("is_playing")),
            "track": item.get("name"),
            "artists": ", ".join(a["name"] for a in item.get("artists", [])),
            "album": (item.get("album") or {}).get("name"),
            "art_url": images[-2]["url"] if len(images) > 1 else (images[0]["url"] if images else None),
            "url": (item.get("external_urls") or {}).get("spotify"),
            "progress_ms": pb.get("progress_ms") or 0,
            "duration_ms": item.get("duration_ms") or 0,
            "device": (pb.get("device") or {}).get("name"),
        }

    def play_pause(self):
        pb = self.sp.current_playback()
        self.sp.pause_playback() if pb and pb.get("is_playing") else self.sp.start_playback()

    def next(self): self.sp.next_track()
    def previous(self): self.sp.previous_track()


class MediaController:
    """Facade used by the rest of the app: perform(action) / set_volume(pct)."""

    def __init__(self):
        self.keys = MediaKeys()
        self.volume = SystemVolume()
        self.spotify = None
        self._spotify_lock = threading.Lock()
        self.backend = "media_keys"
        self.last_error = self.keys.error

    def get_spotify(self):
        """Spotify client for the Now Playing tile, whichever command backend is chosen.
        Raises if spotipy or the SPOTIPY_* env vars are missing."""
        with self._spotify_lock:
            if self.spotify is None:
                self.spotify = SpotifyAPI()
            return self.spotify

    def set_backend(self, name: str):
        if name == "spotify":
            try:
                self.get_spotify()
            except Exception as e:
                self.last_error = f"Spotify unavailable, using media keys: {e}"
                name = "media_keys"
        self.backend = name

    def _run_async(self, fn, *args):
        """Never block the video loop (Spotify calls go over the network)."""
        def wrap():
            try:
                fn(*args)
            except Exception as e:
                self.last_error = f"{getattr(fn, '__name__', 'action')} failed: {e}"
                COMMAND_ERRORS.labels("failed").inc()
                print(f"[media] {self.last_error}")
        threading.Thread(target=wrap, daemon=True).start()

    def _spotify_ready(self):
        """Spotify client if it is configured and logged in, else None."""
        if not os.getenv("SPOTIPY_CLIENT_ID"):
            return None
        try:
            sp = self.get_spotify()
            return sp if sp.is_authorized() else None
        except Exception:
            return None

    def _use_spotify(self) -> bool:
        # chosen in Settings, or forced when OS media keys don't exist (Docker container)
        return self.backend == "spotify" or self.keys.kb is None

    def perform(self, action: str):
        sp = self._spotify_ready() if self._use_spotify() else None
        if self._use_spotify() and sp is None and self.keys.kb is None:
            self.last_error = "No media keys in this environment - connect Spotify on the Now Playing tile."
            COMMAND_ERRORS.labels("no_backend").inc()
            return
        if sp is not None:
            fn = {"PLAY_PAUSE": sp.play_pause, "NEXT": sp.next, "PREVIOUS": sp.previous,
                  "MUTE": sp.mute if self.keys.kb is None else self.keys.mute}.get(action)
        else:
            fn = {"PLAY_PAUSE": self.keys.play_pause, "NEXT": self.keys.next,
                  "PREVIOUS": self.keys.previous, "MUTE": self.keys.mute}.get(action)
        if fn:
            self._run_async(fn)

    def set_volume(self, pct: float):
        if self.volume.available:
            self._run_async(self.volume.set, pct)
            return
        sp = self._spotify_ready()                   # Docker: set Spotify's own volume instead
        if sp is not None:
            self._run_async(sp.set_volume, pct)
