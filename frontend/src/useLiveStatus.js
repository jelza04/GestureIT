import { useEffect, useRef, useState } from "react";

// Opens a WebSocket to the backend and keeps the latest live status.
// New gesture events are passed to onEvent (used for toast notifications).
export function useLiveStatus(onEvent) {
  const [status, setStatus] = useState(null);
  const [connected, setConnected] = useState(false);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    let ws;
    let retry;
    let closed = false;

    const connect = () => {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${window.location.host}/ws/status`);
      ws.onopen = () => setConnected(true);
      ws.onmessage = (msg) => {
        const data = JSON.parse(msg.data);
        setStatus(data.status);
        data.events?.forEach((e) => onEventRef.current?.(e));
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) retry = setTimeout(connect, 1500); // auto-reconnect
      };
      ws.onerror = () => ws.close();
    };

    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      ws?.close();
    };
  }, []);

  return { status, connected };
}
