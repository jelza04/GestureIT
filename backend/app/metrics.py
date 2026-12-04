"""Prometheus metrics, served at GET /metrics.

Prometheus scrapes this page every 30 s. Grafana draws graphs from it, and the
alert rules in k8s/monitoring/ fire when these numbers look wrong.
"""
import time

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from starlette.requests import Request
from starlette.responses import Response

# --- vision pipeline (camera_worker.process_frame)
FRAMES = Counter("gestureit_frames_processed_total", "Camera frames run through hand detection")
FRAME_SECONDS = Histogram(
    "gestureit_frame_processing_seconds", "Time to detect, act and draw one frame",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.15, 0.25, 0.5, 1.0),
)
HAND = Gauge("gestureit_hand_detected", "1 if a hand is in the latest frame, else 0")
FPS = Gauge("gestureit_fps", "Smoothed frames per second of the live pipeline")

# --- media commands (vision/media.MediaController)
COMMANDS = Counter("gestureit_gesture_commands_total", "Media commands sent", ["action"])
COMMAND_ERRORS = Counter("gestureit_command_errors_total", "Media commands that failed", ["reason"])

# --- HTTP API (middleware in main.py)
HTTP_REQUESTS = Counter("gestureit_http_requests_total", "HTTP requests", ["method", "route", "status"])
HTTP_SECONDS = Histogram("gestureit_http_request_seconds", "HTTP request latency", ["route"])


async def http_metrics(request: Request, call_next):
    """Count every HTTP request by route template (/api/events/{id}, not /api/events/42)
    so the number of label values stays small."""
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", None) or "other"   # static files and 404s share one label
        if path != "/metrics":
            HTTP_REQUESTS.labels(request.method, path, str(status)).inc()
            HTTP_SECONDS.labels(path).observe(time.perf_counter() - start)


def metrics_endpoint():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
