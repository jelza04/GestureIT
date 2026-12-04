import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During development the React app runs on :5173 and forwards API,
// WebSocket and image requests to the FastAPI backend on :8000.
const BACKEND = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": BACKEND,
      "/captures": BACKEND,
      "/ws": { target: BACKEND, ws: true },
    },
  },
});
