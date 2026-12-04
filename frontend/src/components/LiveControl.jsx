import { useState } from "react";
import { api, ACTION_LABELS } from "../api";
import FingerChips from "./FingerChips";
import ImagePair from "./ImagePair";
import SpotifyTile from "./SpotifyTile";
import { useBrowserCamera } from "../useBrowserCamera";

export default function LiveControl({ status }) {
  const [camera, setCamera] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [streamKey, setStreamKey] = useState(0);
  const [lastCapture, setLastCapture] = useState(null);

  const running = status?.running;
  const browserMode = status?.camera_source === "browser";   // backend in Docker
  const cam = useBrowserCamera();

  const run = async (fn) => {
    setBusy(true);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const start = () => run(async () => {
    await api.start(Number(camera));
    if (browserMode) {
      try { await cam.start(); }               // this browser reads the webcam
      catch (e) { await api.stop(); throw e; }
    }
    setStreamKey(Date.now()); // force the <img> to reconnect to the stream
  });
  const stop = () => run(async () => { cam.stop(); await api.stop(); });
  const capture = () => run(async () => setLastCapture(await api.capture()));
  const test = (a) => run(() => api.testAction(a));

  const volume = status?.volume;

  return (
    <div className="live-grid">
      <section className="card stream-card">
        <div className="card-head">
          <h2>Live camera</h2>
          {running && <span className="muted">{status?.fps ?? 0} FPS</span>}
        </div>
        <div className="stream">
          {running && browserMode && cam.outputUrl ? (
            <img src={cam.outputUrl} alt="Live annotated webcam stream" />
          ) : running && browserMode ? (
            <div className="placeholder">
              <p>{cam.active ? "Starting camera…" : "The camera was started in another tab. Press Stop camera, then Start camera here."}</p>
            </div>
          ) : running ? (
            <img key={streamKey} src={`/api/stream?k=${streamKey}`} alt="Live annotated webcam stream" />
          ) : (
            <div className="placeholder">
              <i className="logo-mark placeholder-mark" aria-hidden="true" />
              <p>Camera is off. Press <b>Start camera</b> to begin gesture control.</p>
            </div>
          )}
        </div>
        {status?.error && <div className="banner bad">{status.error}</div>}
        {cam.error && <div className="banner bad">{cam.error}</div>}
        {browserMode && (
          <p className="note">Docker mode: your browser reads the webcam and streams it to the backend.</p>
        )}
      </section>

      <aside className="side">
        <section className="card">
          <h2>Control</h2>
          {!browserMode && <label className="field inline">
            Camera index
            <input type="number" min="0" max="10" value={camera} disabled={running}
                   onChange={(e) => setCamera(e.target.value)} />
          </label>}
          <div className="row">
            {running ? (
              <button className="btn danger" disabled={busy} onClick={stop}>Stop camera</button>
            ) : (
              <button className="btn primary" disabled={busy} onClick={start}>Start camera</button>
            )}
            <button className="btn" disabled={busy || !running} onClick={capture}
                    title="Save the current input and output frame">
              Capture frame
            </button>
          </div>
          {status && !status.control_enabled && (
            <p className="note">Commands are switched off in Settings (detection only).</p>
          )}
          {error && <div className="banner bad">{error}</div>}
          {status?.media_error && <div className="banner warn">{status.media_error}</div>}
        </section>

        <SpotifyTile />

        <section className="card">
          <h2>Recognition</h2>
          <div className="metric">
            <span className="label">Hand</span>
            <span className={status?.hand_detected ? "ok-text" : "muted"}>
              {running ? (status?.hand_detected ? "Detected" : "Not in view") : "—"}
            </span>
          </div>
          <div className="metric">
            <span className="label">Gesture</span>
            <span className="big">{running ? status?.gesture ?? "NONE" : "—"}</span>
          </div>
          <div className="metric">
            <span className="label">Fingers</span>
            <FingerChips fingers={running ? status?.fingers : null} />
          </div>
          <div className="metric col">
            <span className="label">Hold progress</span>
            <div className="bar"><div style={{ width: `${(status?.hold_progress ?? 0) * 100}%` }} /></div>
          </div>
          <div className="metric col">
            <span className="label">Volume {volume != null && `· ${Math.round(volume)}%`}</span>
            <div className="bar green"><div style={{ width: `${volume ?? 0}%` }} /></div>
          </div>
          <div className="metric">
            <span className="label">Last action</span>
            <span>{status?.last_action ? ACTION_LABELS[status.last_action] : "—"}</span>
          </div>
          {status?.cooldown_remaining > 0 && (
            <p className="note">Cooldown {status.cooldown_remaining.toFixed(1)} s</p>
          )}
        </section>

        <section className="card">
          <h2>Test media keys</h2>
          <p className="note">Check that the OS receives commands, without using gestures.</p>
          <div className="row wrap">
            <button className="btn small" onClick={() => test("PREVIOUS")}>⏮ Prev</button>
            <button className="btn small" onClick={() => test("PLAY_PAUSE")}>⏯ Play/Pause</button>
            <button className="btn small" onClick={() => test("NEXT")}>⏭ Next</button>
            <button className="btn small" onClick={() => test("MUTE")}>🔇 Mute</button>
          </div>
        </section>
      </aside>

      {lastCapture && (
        <section className="card full">
          <div className="card-head">
            <h2>Last capture</h2>
            <button className="btn small" onClick={() => setLastCapture(null)}>Close</button>
          </div>
          <ImagePair inputUrl={lastCapture.input_url} outputUrl={lastCapture.output_url} />
        </section>
      )}
    </div>
  );
}
