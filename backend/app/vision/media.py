"""Output layer: sends media commands to the OS (or the Spotify Web API)."""
import platform
import subprocess
import threading


class MediaKeys:
    """Global OS media keys - reach Spotify desktop and YouTube in any browser,
    even when those windows are not focused."""

    def __init__(self):
        self.error = None
        try:
            from pynput.keyboard import Controller, Key
            self.kb, self.Key = Controller(), Key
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
        self.auth = SpotifyOAuth(scope="user-modify-playback-state user-read-playback-state")
        self.sp = spotipy.Spotify(auth_manager=self.auth)

    def is_authorized(self) -> bool:
        """True once a token is cached, so API calls won't stop to open a login page."""
        return self.auth.validate_token(self.auth.cache_handler.get_cached_token()) is not None

    def authorize(self):
        """Opens the Spotify consent page and waits for approval (first time only)."""
        self.auth.get_access_token(as_dict=False)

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
                print(f"[media] {self.last_error}")
        threading.Thread(target=wrap, daemon=True).start()

    def perform(self, action: str):
        target = self.spotify if self.backend == "spotify" and self.spotify else self.keys
        fn = {"PLAY_PAUSE": target.play_pause, "NEXT": target.next,
              "PREVIOUS": target.previous, "MUTE": self.keys.mute}.get(action)
        if fn:
            self._run_async(fn)

    def set_volume(self, pct: float):
        self._run_async(self.volume.set, pct)
