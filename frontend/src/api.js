// Thin wrapper around the FastAPI backend.

async function request(path, options = {}) {
  const isForm = options.body instanceof FormData;
  const res = await fetch(path, {
    ...options,
    headers: options.body && !isForm ? { "Content-Type": "application/json" } : undefined,
  });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const data = await res.json();
      msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch { /* not JSON */ }
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  status: () => request("/api/status"),
  start: (camera_index) =>
    request("/api/control/start", { method: "POST", body: JSON.stringify({ camera_index }) }),
  stop: () => request("/api/control/stop", { method: "POST" }),
  capture: () => request("/api/capture", { method: "POST" }),
  testAction: (action) => request(`/api/test-action/${action}`, { method: "POST" }),
  nowPlaying: () => request("/api/spotify/now-playing"),
  spotifyConnect: () => request("/api/spotify/connect", { method: "POST" }),
  spotifyControl: (action) => request(`/api/spotify/control/${action}`, { method: "POST" }),
  getVolume: () => request("/api/volume"),
  setVolume: (data) => request("/api/volume", { method: "PUT", body: JSON.stringify(data) }),

  analyze: (file, mirror = false) => {
    const fd = new FormData();
    fd.append("file", file);
    return request(`/api/analyze?mirror=${mirror}`, { method: "POST", body: fd });
  },

  events: ({ limit = 30, offset = 0, source = "" } = {}) =>
    request(`/api/events?limit=${limit}&offset=${offset}${source ? `&source=${source}` : ""}`),
  deleteEvent: (id) => request(`/api/events/${id}`, { method: "DELETE" }),
  stats: () => request("/api/stats"),

  getSettings: () => request("/api/settings"),
  saveSettings: (data) => request("/api/settings", { method: "PUT", body: JSON.stringify(data) }),
};

export const ACTION_LABELS = {
  PLAY_PAUSE: "Play / Pause",
  NEXT: "Next track",
  PREVIOUS: "Previous track",
  MUTE: "Mute",
  VOLUME: "Volume",
  CAPTURE: "Manual capture",
  NONE: "No action",
};
