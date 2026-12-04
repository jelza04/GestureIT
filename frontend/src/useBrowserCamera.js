import { useCallback, useEffect, useRef, useState } from "react";

// Browser camera mode (used when the backend runs in Docker and cannot see the webcam):
// read the webcam here, send each frame as a JPEG over /ws/frames, and show the
// annotated output JPEG the backend sends back. One frame is in flight at a time,
// so a slow backend lowers the frame rate instead of building up a queue.
const WIDTH = 960;
const HEIGHT = 540;
const QUALITY = 0.7;

export function useBrowserCamera() {
  const [outputUrl, setOutputUrl] = useState(null);
  const [error, setError] = useState(null);
  const [active, setActive] = useState(false);
  const state = useRef({ stream: null, ws: null, video: null, canvas: null, url: null, stopped: true });

  const stop = useCallback(() => {
    const s = state.current;
    s.stopped = true;
    s.ws?.close();
    s.stream?.getTracks().forEach((t) => t.stop());
    if (s.url) URL.revokeObjectURL(s.url);
    Object.assign(s, { stream: null, ws: null, url: null });
    setOutputUrl(null);
    setActive(false);
  }, []);

  const start = useCallback(async () => {
    setError(null);
    const s = state.current;
    try {
      s.stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: WIDTH }, height: { ideal: HEIGHT } }, audio: false,
      });
    } catch (e) {
      setError(`Camera permission denied or no webcam found (${e.name}).`);
      throw e;
    }
    s.video = document.createElement("video");
    s.video.muted = true;
    s.video.playsInline = true;
    s.video.srcObject = s.stream;
    await s.video.play();
    s.canvas = document.createElement("canvas");
    s.canvas.width = WIDTH;
    s.canvas.height = HEIGHT;
    const ctx = s.canvas.getContext("2d");

    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/frames`);
    ws.binaryType = "blob";
    s.ws = ws;
    s.stopped = false;

    const sendFrame = () => {
      if (s.stopped || ws.readyState !== WebSocket.OPEN) return;
      ctx.drawImage(s.video, 0, 0, WIDTH, HEIGHT);
      s.canvas.toBlob((blob) => {
        if (blob && !s.stopped && ws.readyState === WebSocket.OPEN) ws.send(blob);
      }, "image/jpeg", QUALITY);
    };
    ws.onopen = sendFrame;
    ws.onmessage = (msg) => {
      if (msg.data.size > 0) {
        const url = URL.createObjectURL(msg.data);
        if (s.url) URL.revokeObjectURL(s.url);
        s.url = url;
        setOutputUrl(url);
      }
      sendFrame();                       // next frame only after the reply arrives
    };
    ws.onerror = () => setError("Lost connection to the backend frame stream.");
    setActive(true);
  }, []);

  useEffect(() => stop, [stop]);         // release the webcam when leaving the page

  return { start, stop, outputUrl, error, active };
}
