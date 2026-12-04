import { useRef, useState } from "react";
import { api, ACTION_LABELS } from "../api";
import FingerChips from "./FingerChips";
import ImagePair from "./ImagePair";

// Upload a still photo of a hand and get the annotated output image back.
export default function ImageTest() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [mirror, setMirror] = useState(false);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [drag, setDrag] = useState(false);
  const inputRef = useRef();

  const pick = (f) => {
    if (!f) return;
    setFile(f);
    setResult(null);
    setError(null);
    setPreview(URL.createObjectURL(f));
  };

  const analyze = async () => {
    setBusy(true);
    setError(null);
    try {
      setResult(await api.analyze(file, mirror));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      <section className="card">
        <h2>Test with an image</h2>
        <p className="note">
          Upload a clear photo of one hand showing a gesture. The system detects the 21 hand landmarks,
          works out which fingers are up, classifies the gesture and draws the result on an output image.
        </p>
        <div
          className={`drop ${drag ? "drag" : ""}`}
          onClick={() => inputRef.current.click()}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }}
        >
          {preview ? <img src={preview} alt="Selected" /> : <p>Drop an image here or click to choose (JPG/PNG)</p>}
          <input ref={inputRef} type="file" accept="image/*" hidden onChange={(e) => pick(e.target.files[0])} />
        </div>
        <div className="row">
          <label className="check">
            <input type="checkbox" checked={mirror} onChange={(e) => setMirror(e.target.checked)} />
            Mirror image first (match the live webcam view)
          </label>
          <button className="btn primary" disabled={!file || busy} onClick={analyze}>
            {busy ? "Analysing…" : "Analyse image"}
          </button>
        </div>
        {error && <div className="banner bad">{error}</div>}
      </section>

      {result && (
        <section className="card">
          <h2>Result</h2>
          <ImagePair inputUrl={result.input_url} outputUrl={result.output_url} />
          <table className="kv">
            <tbody>
              <tr><th>Hand detected</th><td>{result.hand_detected ? "Yes" : "No"}</td></tr>
              {result.detection_confidence != null && (
                <tr><th>Detection confidence</th><td>{(result.detection_confidence * 100).toFixed(1)}%</td></tr>
              )}
              <tr><th>Finger states</th><td><FingerChips fingers={result.fingers} /> <code>{result.fingers ?? "—"}</code></td></tr>
              <tr><th>Gesture</th><td><b>{result.gesture}</b></td></tr>
              <tr>
                <th>Mapped action</th>
                <td>
                  {ACTION_LABELS[result.action] ?? result.action}
                  {result.value != null && ` → ${Math.round(result.value)}%`}
                </td>
              </tr>
              <tr><th>Why</th><td>{result.explanation}</td></tr>
              <tr><th>Landmarks found</th><td>{result.landmarks.length} / 21</td></tr>
              <tr><th>Processing time</th><td>{result.processing_ms} ms ({result.image_size.join(" × ")} px)</td></tr>
            </tbody>
          </table>
          {result.landmarks.length > 0 && (
            <details>
              <summary>Landmark coordinates (normalised 0–1)</summary>
              <div className="lm-grid">
                {result.landmarks.map((p) => (
                  <span key={p.id}><b>{p.id}</b> ({p.x.toFixed(3)}, {p.y.toFixed(3)})</span>
                ))}
              </div>
            </details>
          )}
        </section>
      )}
    </div>
  );
}
