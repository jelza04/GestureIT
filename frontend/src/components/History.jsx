import { useEffect, useState } from "react";
import { api, ACTION_LABELS } from "../api";
import ImagePair from "./ImagePair";

const PAGE = 24;

export default function History({ version }) {
  const [events, setEvents] = useState([]);
  const [stats, setStats] = useState(null);
  const [source, setSource] = useState("");
  const [more, setMore] = useState(false);
  const [error, setError] = useState(null);

  const load = async (offset = 0) => {
    try {
      const [rows, st] = await Promise.all([api.events({ limit: PAGE, offset, source }), api.stats()]);
      setEvents((prev) => (offset ? [...prev, ...rows] : rows));
      setMore(rows.length === PAGE);
      setStats(st);
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => { load(0); }, [source, version]); // eslint-disable-line react-hooks/exhaustive-deps

  const remove = async (id) => {
    await api.deleteEvent(id);
    setEvents((ev) => ev.filter((e) => e.id !== id));
    setStats(await api.stats());
  };

  const maxAction = Math.max(1, ...Object.values(stats?.by_action ?? {}));

  return (
    <div className="stack">
      {stats && (
        <section className="stats">
          <div className="stat"><b>{stats.total_events}</b><span>Events logged</span></div>
          <div className="stat"><b>{stats.by_source.live ?? 0}</b><span>Live gestures</span></div>
          <div className="stat"><b>{stats.by_source.upload ?? 0}</b><span>Images analysed</span></div>
          <div className="stat"><b>{stats.sessions}</b><span>Sessions ({stats.minutes_controlled} min)</span></div>
        </section>
      )}

      {stats && Object.keys(stats.by_action).length > 0 && (
        <section className="card">
          <h2>Actions performed</h2>
          {Object.entries(stats.by_action).sort((a, b) => b[1] - a[1]).map(([a, n]) => (
            <div key={a} className="hbar">
              <span>{ACTION_LABELS[a] ?? a}</span>
              <div><div style={{ width: `${(n / maxAction) * 100}%` }} /></div>
              <b>{n}</b>
            </div>
          ))}
        </section>
      )}

      <section className="card">
        <div className="card-head">
          <h2>Gesture log</h2>
          <select value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="">All sources</option>
            <option value="live">Live webcam</option>
            <option value="upload">Uploaded images</option>
            <option value="manual">Manual captures</option>
          </select>
        </div>
        {error && <div className="banner bad">{error}</div>}
        {events.length === 0 && <p className="muted">No events yet. Use Live Control or Image Test.</p>}
        <div className="event-grid">
          {events.map((e) => (
            <article key={e.id} className="event">
              <ImagePair inputUrl={e.input_url} outputUrl={e.output_url} compact />
              <div className="event-meta">
                <div>
                  <b>{ACTION_LABELS[e.action] ?? e.action}</b>
                  {e.value != null && ` · ${Math.round(e.value)}%`}
                  <div className="muted small">
                    {e.gesture} · {e.source} · {e.created_at.replace("T", " ")}
                  </div>
                  {e.explanation && <div className="small">{e.explanation}</div>}
                </div>
                <button className="btn small ghost" title="Delete" onClick={() => remove(e.id)}>✕</button>
              </div>
            </article>
          ))}
        </div>
        {more && <button className="btn" onClick={() => load(events.length)}>Load more</button>}
      </section>
    </div>
  );
}
