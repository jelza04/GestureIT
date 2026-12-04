import { useEffect, useRef, useState } from "react";
import { api } from "../api";

const POLL_MS = 3000;

const fmt = (ms) => {
  const s = Math.max(0, Math.floor(ms / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

export default function SpotifyTile() {
  const [np, setNp] = useState(null);
  const [fetchedAt, setFetchedAt] = useState(0);
  const [now, setNow] = useState(Date.now());
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState(null);
  const [speaker, setSpeaker] = useState(null);   // { volume, muted } of the PC speakers
  const dragging = useRef(false);
  const sendTimer = useRef(null);

  const load = async () => {
    try {
      setNp(await api.nowPlaying());
      setFetchedAt(Date.now());
    } catch (e) {
      setNp({ available: false, reason: `error: ${e.message}` });
    }
  };

  const loadSpeaker = async () => {
    if (dragging.current) return;          // don't fight the slider while it's being moved
    try { setSpeaker(await api.getVolume()); } catch { /* backend offline */ }
  };

  useEffect(() => {
    load();
    loadSpeaker();
    const poll = setInterval(() => { if (!document.hidden) { load(); loadSpeaker(); } }, POLL_MS);
    const tick = setInterval(() => setNow(Date.now()), 1000);   // smooth progress between polls
    return () => { clearInterval(poll); clearInterval(tick); };
  }, []);

  const connect = async () => {
    setConnecting(true);
    setError(null);
    try {
      const r = await api.spotifyConnect();
      if (r.login_url) {                 // Docker: Spotify redirects back to /api/spotify/callback
        window.location.href = r.login_url;
        return;
      }
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setConnecting(false);
    }
  };

  const control = async (action) => {
    try {
      const r = await api.spotifyControl(action);
      setError(r.note);            // e.g. "needs Premium - used media keys instead"
      setTimeout(load, 500);       // give Spotify a moment, then refresh the tile
      setTimeout(load, 1500);
    } catch (e) {
      setError(e.message);
    }
  };

  const changeVolume = (v) => {
    setSpeaker((sp) => ({ ...sp, volume: v, muted: false }));
    clearTimeout(sendTimer.current);       // send at most every 120 ms while dragging
    sendTimer.current = setTimeout(() => {
      api.setVolume({ volume: v, muted: false }).catch((e) => setError(e.message));
    }, 120);
  };

  const toggleMute = async () => {
    try { setSpeaker(await api.setVolume({ muted: !speaker?.muted })); }
    catch (e) { setError(e.message); }
  };

  const speakerRow = speaker?.volume != null && (
    <div className="speaker">
      <button className={`btn small ${speaker.muted ? "danger" : ""}`} onClick={toggleMute}
              title={speaker.muted ? "Unmute speakers" : "Mute speakers"}>
        {speaker.muted ? "🔇" : speaker.volume < 40 ? "🔉" : "🔊"}
      </button>
      <input type="range" min="0" max="100" value={speaker.volume} aria-label="Speaker volume"
             onPointerDown={() => { dragging.current = true; }}
             onPointerUp={() => { dragging.current = false; }}
             onChange={(e) => changeVolume(Number(e.target.value))} />
      <span className="small muted speaker-pct">{speaker.muted ? "MUTE" : `${speaker.volume}%`}</span>
    </div>
  );

  let body;
  if (!np) {
    body = <p className="note">Loading…</p>;
  } else if (np.reason === "not_configured") {
    body = (
      <p className="note">
        Set <code>SPOTIPY_CLIENT_ID</code> and <code>SPOTIPY_CLIENT_SECRET</code> before starting the
        backend to see what's playing.
      </p>
    );
  } else if (np.reason === "not_connected") {
    body = (
      <>
        <p className="note">Connect once to show your current track here.</p>
        <div className="row">
          <button className="btn primary small" disabled={connecting} onClick={connect}>
            {connecting ? "Approve in browser…" : "Connect Spotify"}
          </button>
        </div>
      </>
    );
  } else if (!np.available) {
    body = <p className="note bad-text">{np.reason?.replace(/^error: /, "") ?? "Spotify unavailable"}</p>;
  } else if (!np.track) {
    body = <p className="note">Nothing playing. Start a song in Spotify.</p>;
  } else {
    const progress = Math.min(
      np.duration_ms,
      np.progress_ms + (np.playing ? now - fetchedAt : 0),
    );
    body = (
      <>
        <div className="np">
          {np.art_url ? <img className="np-art" src={np.art_url} alt="" /> : <div className="np-art" />}
          <div className="np-info">
            <a className="np-track" href={np.url} target="_blank" rel="noreferrer" title={np.track}>
              {np.track}
            </a>
            <span className="np-artist" title={np.artists}>{np.artists}</span>
            <span className="np-device muted small">
              {np.playing ? "▶ Playing" : "❚❚ Paused"}{np.device ? ` · ${np.device}` : ""}
            </span>
          </div>
        </div>
        <div className="np-time small muted">
          <span>{fmt(progress)}</span>
          <div className="bar green"><div style={{ width: `${(progress / (np.duration_ms || 1)) * 100}%` }} /></div>
          <span>{fmt(np.duration_ms)}</span>
        </div>
        <div className="row np-controls">
          <button className="btn small" onClick={() => control("PREVIOUS")} title="Previous">⏮</button>
          <button className="btn small primary" onClick={() => control("PLAY_PAUSE")} title="Play / Pause">
            {np.playing ? "❚❚" : "▶"}
          </button>
          <button className="btn small" onClick={() => control("NEXT")} title="Next">⏭</button>
        </div>
      </>
    );
  }

  return (
    <section className="card spotify-tile">
      <h2>Now playing</h2>
      {body}
      {speakerRow}
      {error && <div className="banner bad">{error}</div>}
    </section>
  );
}
