"""FastAPI entry point.

Run from the backend/ folder:
    uvicorn app.main:app --reload --port 8000
API docs: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import CAPTURE_DIR, FRONTEND_DIST
from .database import Base, SessionLocal, engine
from .metrics import http_metrics, metrics_endpoint
from .routers import analyze, control, events, settings, spotify
from .services.settings_service import get_settings
from .services.state import worker


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)          # creates the SQLite tables on first run
    with SessionLocal() as db:
        worker.apply_settings(get_settings(db))
    yield
    worker.stop()                             # release the webcam on shutdown


app = FastAPI(title="GestureIT API", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])

app.include_router(control.router)
app.include_router(control.ws_router)
app.include_router(analyze.router)
app.include_router(events.router)
app.include_router(settings.router)
app.include_router(spotify.router)


@app.get("/api/health")
def health():
    return {"ok": True}


# Prometheus scrape endpoint (registered before the "/" static mount, which would swallow it)
app.middleware("http")(http_metrics)
app.add_api_route("/metrics", metrics_endpoint, include_in_schema=False)


# saved input/output images
app.mount("/captures", StaticFiles(directory=CAPTURE_DIR), name="captures")

# serve the built React app (after `npm run build`) so one command runs everything
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
