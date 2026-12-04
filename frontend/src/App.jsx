import { useCallback, useState } from "react";
import { ACTION_LABELS } from "./api";
import { useLiveStatus } from "./useLiveStatus";
import LiveControl from "./components/LiveControl";
import ImageTest from "./components/ImageTest";
import History from "./components/History";
import Settings from "./components/Settings";
import GestureGuide from "./components/GestureGuide";

const TABS = [
  { id: "live", label: "Live Control" },
  { id: "image", label: "Image Test" },
  { id: "history", label: "History" },
  { id: "settings", label: "Settings" },
  { id: "guide", label: "Gesture Guide" },
];

export default function App() {
  const [tab, setTab] = useState("live");
  const [toasts, setToasts] = useState([]);
  const [historyVersion, setHistoryVersion] = useState(0);

  const onEvent = useCallback((e) => {
    const id = `${e.id}-${Date.now()}`;
    const text = e.action === "VOLUME"
      ? `Volume set to ${Math.round(e.value)}%`
      : `${ACTION_LABELS[e.action] ?? e.action} · ${e.gesture}`;
    setToasts((t) => [...t.slice(-3), { id, text }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 2500);
    setHistoryVersion((v) => v + 1);
  }, []);

  const { status, connected } = useLiveStatus(onEvent);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo" aria-hidden="true"><i className="logo-mark" /></span>
          <div>
            <h1>GestureIT</h1>
            <p>Hands-free Spotify &amp; YouTube control with computer vision</p>
          </div>
        </div>
        <div className="pills">
          <span className={`pill ${connected ? "ok" : "bad"}`}>
            {connected ? "Backend connected" : "Backend offline"}
          </span>
          <span className={`pill ${status?.running ? "ok" : "idle"}`}>
            {status?.running ? "Camera on" : "Camera off"}
          </span>
        </div>
      </header>

      <nav className="tabs">
        {TABS.map((t) => (
          <button key={t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>

      <main>
        {!connected && (
          <div className="banner warn">
            Can't reach the backend. Start it with <code>uvicorn app.main:app --port 8000</code> in the
            <code>backend</code> folder.
          </div>
        )}
        {tab === "live" && <LiveControl status={status} />}
        {tab === "image" && <ImageTest />}
        {tab === "history" && <History version={historyVersion} />}
        {tab === "settings" && <Settings />}
        {tab === "guide" && <GestureGuide />}
      </main>

      <div className="toasts">
        {toasts.map((t) => (
          <div key={t.id} className="toast">{t.text}</div>
        ))}
      </div>
    </div>
  );
}
