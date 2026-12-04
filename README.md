# GestureIT — Gesture-Based Hands-Free Media Controller

Control Spotify and YouTube with hand gestures through a webcam, using real-time computer vision (MediaPipe + OpenCV). It is a full-stack app: **React** dashboard, **FastAPI** backend, **SQLite** database.

## Architecture

```
 Webcam ──► OpenCV capture ──► MediaPipe Hand Landmarker (21 landmarks)
                                        │
                                        ▼
                     Finger-state rules ─► Gesture classifier ─► Gesture engine
                                                                (hold / swipe / pinch,
                                                                 cooldown, smoothing)
                                        │                                 │
                     annotated OUTPUT image                     media command
                     (landmarks, gesture, volume)        (OS media keys / volume /
                                        │                   optional Spotify API)
                                        ▼
   FastAPI ── MJPEG stream ──► React dashboard (Live Control)
           ── WebSocket status ─► live gesture, fingers, volume, toasts
           ── REST API ─────────► Image Test, History, Settings
           ── SQLite ───────────  sessions, gesture_events (+ input/output image paths), settings
```

The backend must run **on the same computer as the webcam**, because it reads the camera and sends media keys to that computer's OS.

## Folder structure

```
gesture-media-controller/
├── backend/
│   ├── requirements.txt
│   └── app/
│       ├── main.py               FastAPI app, routers, static files
│       ├── config.py             paths and constants
│       ├── database.py           SQLAlchemy engine + session
│       ├── models.py             DB tables
│       ├── schemas.py            request/response models
│       ├── vision/
│       │   ├── gestures.py       finger detection, classification, GestureEngine
│       │   ├── landmarker.py     MediaPipe model loading
│       │   ├── drawing.py        draws the output image (skeleton, labels, HUD)
│       │   └── media.py          media keys, system volume, Spotify API
│       ├── services/
│       │   ├── camera_worker.py  background webcam → vision → command loop
│       │   ├── event_store.py    saves input/output images + DB rows
│       │   ├── settings_service.py
│       │   └── state.py          shared worker/controller instances
│       └── routers/
│           ├── control.py        start/stop, stream, WebSocket, capture
│           ├── analyze.py        image upload → output image
│           ├── events.py         history + statistics
│           └── settings.py       calibration settings
├── .github/workflows/ci.yml      CI: test, build, scan, push image
├── Jenkinsfile                   CD: deploy, smoke test, rollback
├── k8s/
│   ├── base/                     Deployment, Service, PVC, ConfigMap
│   ├── overlays/dev/             namespace + image tag
│   └── monitoring/               ServiceMonitor, alert rules, Grafana dashboard
└── frontend/
    ├── package.json, vite.config.js, index.html
    └── src/
        ├── App.jsx, api.js, useLiveStatus.js, styles.css
        └── components/  LiveControl, ImageTest, History, Settings, GestureGuide, ImagePair, FingerChips
```

## Setup

Requirements: **Python 3.10–3.12**, **Node.js 20.19+ or 22.12+**, a webcam.

### 1. Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate             # Windows
# source venv/bin/activate        # macOS / Linux
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

On first start the database `backend/data/gesture_controller.db` is created. The hand model `backend/models/hand_landmarker.task` (~8 MB) downloads the first time you start the camera or analyse an image. API docs: http://localhost:8000/docs

### 2. Frontend (second terminal)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.

**Quick start on Windows:** after the one-time setup above, double-click `start.bat`. It loads `spotify.env`, builds the dashboard if needed, starts the backend and opens http://localhost:8000.

**One-command option:** run `npm run build` once in `frontend/`. The backend then serves the dashboard itself at http://localhost:8000.

## Run with Docker

Needs Docker Desktop. Nothing else (no Python or Node) has to be installed.

```powershell
docker.bat            # or: .\docker.ps1        build + start, opens http://localhost:8000
docker.bat down       # stop (history and Spotify login are kept in Docker volumes)
docker.bat logs       # follow the backend log
```

On other systems: `docker compose up -d --build`.

A container cannot see the webcam, press media keys or change the PC volume, so Docker runs in **browser camera mode**:

- The dashboard reads the webcam (the browser asks for permission) and streams frames to the backend over `/ws/frames`; the backend runs the same pipeline and returns the output image.
- Commands go to **Spotify through its Web API** (Spotify Premium). Volume and mute change Spotify's own volume. YouTube is not controlled in Docker.
- **Spotify setup:** put your keys in `spotify.env`, and in your Spotify app settings add the redirect URI `http://127.0.0.1:8000/api/spotify/callback` (keep the `:8888` one for the normal run). Then press **Connect Spotify** on the Now Playing tile.
- Use the native run (`start.bat`) for full YouTube, media-key and system-volume control.
- The project folder is on OneDrive, which Docker cannot read directly, so `docker.ps1` copies it to `%LOCALAPPDATA%\GestureIT-docker` and builds from there.

## DevOps: CI/CD, Kubernetes and monitoring

Every push to `main` is tested, built, deployed to Kubernetes and monitored, with no manual steps.

```
git push ──► GitHub Actions (CI) ──► GHCR image :<commit-sha> ──► Jenkins (CD) ──► Kubernetes ──► Prometheus ──► Grafana
             test, lint, build,                                   wait for image,   gestureit-dev    scrape /metrics   dashboard
             Trivy scan, push                                     deploy, smoke      namespace        5 alert rules
                                                                  test, rollback
```

| Part | Tool | Where |
|---|---|---|
| CI | GitHub Actions: pytest, ruff, frontend build, Docker build, Trivy scan, push to GHCR | `.github/workflows/ci.yml` |
| CD | Jenkins (runs on the same PC as the cluster, polls Git every 2 min) | `Jenkinsfile` |
| Runtime | Kubernetes (Docker Desktop), Kustomize base + dev overlay | `k8s/base/`, `k8s/overlays/dev/` |
| Monitoring | kube-prometheus-stack: ServiceMonitor, PrometheusRule, Grafana dashboard as code | `k8s/monitoring/` |
| Metrics | `/metrics` endpoint (prometheus-client) | `backend/app/metrics.py` |

### CI: GitHub Actions

- **test** job (every push and pull request): `ruff check app --select E9,F`, `pytest -q tests`, `npm ci && npm run build`.
- **image** job (push to `main` only): builds the Docker image, pushes `ghcr.io/jelza04/gestureit:<commit-sha>`, then scans it with Trivy.
- Every image is tagged with its commit, so the exact tested build is what gets deployed, and old versions stay available for rollback.

### CD: Jenkins

GitHub's runners can't reach a cluster on a laptop, so Jenkins, running next to it, does the deploy. The `gestureit-cd` pipeline job reads the `Jenkinsfile` from this repo:

1. **Checkout** the new commit.
2. **Wait for CI image**: polls GHCR until `gestureit:<sha>` exists (if CI failed, nothing is deployed).
3. **Validate manifests**: sets the image tag in the dev overlay, `kubectl apply -k k8s/overlays/dev --dry-run=server`.
4. **Deploy**: `kubectl apply -k`, then `kubectl rollout status`.
5. **Smoke test**: calls `/api/health` and `/api/status` inside the Pod.
6. On failure after deploying: **automatic rollback** with `kubectl rollout undo`.

Jenkins needs a **Secret file** credential with ID `kubeconfig` whose server is `https://host.docker.internal:<port>` and `tls-server-name: localhost`.

### Kubernetes

- `Deployment` with 1 replica and the `Recreate` strategy (SQLite and the live camera session must not run twice), non-root user (uid 10001), readiness and liveness probes on `/api/health`, CPU/memory requests and limits.
- `PersistentVolumeClaim` (1 Gi) for the database and saved images, so history survives Pod restarts.
- `ConfigMap` for settings; Spotify keys come from a `Secret` named `spotify` that is created by hand and never committed:

```powershell
kubectl -n gestureit-dev create secret generic spotify `
  --from-literal=SPOTIPY_CLIENT_ID=... --from-literal=SPOTIPY_CLIENT_SECRET=...
kubectl -n gestureit-dev port-forward svc/gestureit 8000:80     # open http://localhost:8000
```

The browser only allows the webcam on `localhost` or HTTPS, which is why the app is opened through `port-forward`.

### Monitoring: Prometheus and Grafana

The app exposes these metrics at `/metrics`:

| Metric | Meaning |
|---|---|
| `gestureit_frames_processed_total` | frames run through hand detection |
| `gestureit_frame_processing_seconds` | time per frame (histogram, used for p50/p95/p99) |
| `gestureit_fps`, `gestureit_hand_detected` | live frame rate, hand in view (0/1) |
| `gestureit_gesture_commands_total{action}` | media commands sent per action |
| `gestureit_command_errors_total{reason}` | failed commands |
| `gestureit_http_requests_total`, `gestureit_http_request_seconds` | API traffic and latency per route |

`k8s/monitoring/` is deployed by Jenkins together with the app:

- **ServiceMonitor**: Prometheus scrapes the `gestureit` Service every 15 s.
- **PrometheusRule**: `GestureITDown`, `GestureITSlowFrames` (p95 > 250 ms), `GestureITCommandErrors`, `GestureITHttp5xx`, `GestureITPodRestarting`.
- **Grafana dashboard** (ConfigMap with label `grafana_dashboard: "1"`): 13 panels for status, frame time, commands, errors, API and Pod CPU/memory.

```powershell
kubectl -n monitoring port-forward svc/kube-prometheus-stack-prometheus 9090:9090   # Prometheus: Status > Targets, Alerts
kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80        # Grafana: Dashboards > GestureIT
```

## Using it

1. Open Spotify or a YouTube video and start playback.
2. In **Live Control**, press **Start camera**. Allow camera access if your OS asks.
3. Use the gestures below. The live view shows landmarks, the detected gesture, a hold-progress ring and the volume bar.
4. **Capture frame** saves the current input and output images.
5. In **Image Test**, upload a photo of a hand to get an annotated output image and an explanation of the result.
6. **History** lists every event with its input/output image pair and statistics.
7. **Settings** adjusts thresholds. Changes are stored in the DB and apply immediately.

| Gesture | Action |
|---|---|
| Open palm, held still ~0.5 s | Play / Pause |
| Swipe right / left | Next / Previous track |
| Two fingers (V), held | Next track |
| Three fingers, held | Previous track |
| Fist, held | Mute toggle |
| Thumb + index only, spread/close | Volume 0–100 % |

## Database schema

| Table | Columns |
|---|---|
| `sessions` | id, started_at, ended_at, camera_index |
| `gesture_events` | id, session_id → sessions, created_at, source (live/upload/manual), gesture, action, value, fingers, explanation, input_image, output_image |
| `settings` | id, hold_s, cooldown_s, still_tol, swipe_window_s, swipe_min_dx, swipe_max_dy, pinch_min, pinch_max, vol_alpha, camera_index, backend, control_enabled, save_images |

Images are saved in `backend/data/captures/<date>/…_input.jpg` and `…_output.jpg`.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/status` | current live status |
| POST | `/api/control/start` | start webcam control (`{camera_index}`) |
| POST | `/api/control/stop` | stop |
| GET | `/api/stream` | MJPEG stream of annotated frames |
| WS | `/ws/status` | live status + new events |
| POST | `/api/capture` | save current input/output frame pair |
| POST | `/api/test-action/{action}` | fire PLAY_PAUSE / NEXT / PREVIOUS / MUTE |
| POST | `/api/analyze` | upload image → output image + gesture |
| GET | `/api/events` | history (`limit`, `offset`, `source`) |
| DELETE | `/api/events/{id}` | delete an event and its images |
| GET | `/api/stats` | counts by action/source, sessions |
| GET/PUT | `/api/settings` | read / update calibration |

## Optional: Spotify Web API

Needs Spotify Premium.

1. Create an app at developer.spotify.com and add the redirect URI `http://127.0.0.1:8888/callback`.
2. Copy `spotify.env.example` to `spotify.env` and fill in your Client ID and secret (`start.bat` loads it), or set `SPOTIPY_CLIENT_ID`, `SPOTIPY_CLIENT_SECRET` and `SPOTIPY_REDIRECT_URI` yourself before starting the backend.
3. Choose **Spotify Web API** in Settings.

Volume still uses the system volume, so YouTube is covered too.

## Troubleshooting

- **"Could not open webcam"**: close other apps using the camera (Zoom, Teams), or try camera index 1.
- **Commands don't reach the player**: use the **Test media keys** buttons. On macOS, give your terminal *Accessibility* permission (System Settings → Privacy & Security).
- **Gestures fire too easily or not at all**: raise or lower *Hold time*, *Cooldown* and *Swipe distance* in Settings.
- **Model download fails**: download `hand_landmarker.task` manually from the URL in `backend/app/config.py` into `backend/models/`.
