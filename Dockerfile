# GestureIT - one image with the FastAPI backend and the built React dashboard.
# In Docker the browser reads the webcam (GESTUREIT_CAMERA=browser) and commands go
# to Spotify through its Web API, because a container has no camera, keyboard or speakers.

# ---- 1. build the dashboard ------------------------------------------------
FROM node:22-alpine AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 2. backend runtime ----------------------------------------------------
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# libGL/glib for OpenCV, EGL/GLES for the MediaPipe runtime, PortAudio because mediapipe imports sounddevice
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgl1 libegl1 libgles2 libglib2.0-0 libportaudio2 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install -r requirements.txt
COPY backend/app ./app
COPY --from=frontend /src/dist /app/frontend/dist

# the hand model is inside the image, so the app never needs to download it at start-up
ADD https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task \
    /app/backend/models/hand_landmarker.task

# run as a normal user, not root
RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app

# Docker checks every 30 s that the app answers
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"

ENV GESTUREIT_CAMERA=browser \
    SPOTIPY_REDIRECT_URI=http://127.0.0.1:8000/api/spotify/callback \
    SPOTIFY_CACHE_PATH=/app/backend/data/.spotify_cache
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
