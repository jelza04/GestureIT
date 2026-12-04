import { useEffect, useState } from "react";
import { api } from "../api";

// [key, label, min, max, step, help]
const SLIDERS = [
  ["hold_s", "Hold time (s)", 0.1, 2, 0.05, "How long a static gesture must be held before it fires."],
  ["cooldown_s", "Cooldown (s)", 0.2, 4, 0.1, "Minimum gap between two commands, prevents double triggers."],
  ["still_tol", "Stillness tolerance", 0.01, 0.2, 0.01, "How much the hand may drift while holding a gesture."],
  ["swipe_min_dx", "Swipe distance", 0.05, 0.6, 0.01, "Horizontal travel (fraction of frame width) needed for a swipe."],
  ["swipe_max_dy", "Swipe vertical limit", 0.02, 0.4, 0.01, "Ignore swipes that move too much up/down."],
  ["swipe_window_s", "Swipe time window (s)", 0.1, 1.2, 0.05, "The swipe must complete within this time."],
  ["pinch_min", "Pinch → 0 %", 0, 0.8, 0.01, "Thumb-index gap (relative to hand size) treated as 0 % volume."],
  ["pinch_max", "Pinch → 100 %", 0.4, 2.5, 0.01, "Thumb-index gap treated as 100 % volume."],
  ["vol_alpha", "Volume smoothing", 0.05, 1, 0.05, "Lower = smoother but slower volume changes."],
];

export default function Settings() {
  const [s, setS] = useState(null);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => { api.getSettings().then(setS).catch((e) => setError(e.message)); }, []);

  const set = (k, v) => { setS((p) => ({ ...p, [k]: v })); setSaved(false); };

  const save = async () => {
    try {
      setS(await api.saveSettings(s));
      setSaved(true);
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  };

  if (!s) return <section className="card">{error ? <div className="banner bad">{error}</div> : "Loading…"}</section>;

  return (
    <div className="stack">
      <section className="card">
        <h2>Preferences</h2>
        <div className="form-grid">
          <label className="field">
            Default camera index
            <input type="number" min="0" max="10" value={s.camera_index}
                   onChange={(e) => set("camera_index", Number(e.target.value))} />
          </label>
          <label className="field">
            Command output
            <select value={s.backend} onChange={(e) => set("backend", e.target.value)}>
              <option value="media_keys">System media keys (Spotify app + YouTube)</option>
              <option value="spotify">Spotify Web API (Premium)</option>
            </select>
          </label>
          <label className="check">
            <input type="checkbox" checked={s.control_enabled} onChange={(e) => set("control_enabled", e.target.checked)} />
            Send media commands (off = detection only, useful for demos)
          </label>
          <label className="check">
            <input type="checkbox" checked={s.save_images} onChange={(e) => set("save_images", e.target.checked)} />
            Save input/output images for every live gesture
          </label>
        </div>
      </section>

      <section className="card">
        <h2>Gesture calibration</h2>
        <div className="sliders">
          {SLIDERS.map(([k, label, min, max, step, help]) => (
            <label key={k} className="slider">
              <div className="slider-head"><span>{label}</span><b>{Number(s[k]).toFixed(2)}</b></div>
              <input type="range" min={min} max={max} step={step} value={s[k]}
                     onChange={(e) => set(k, Number(e.target.value))} />
              <small>{help}</small>
            </label>
          ))}
        </div>
      </section>

      <div className="row">
        <button className="btn primary" onClick={save}>Save settings</button>
        {saved && <span className="ok-text">Saved. Changes apply immediately.</span>}
        {error && <span className="bad-text">{error}</span>}
      </div>
    </div>
  );
}
