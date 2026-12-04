"""/metrics wiring, tested on a tiny app so CI needs no OpenCV/MediaPipe."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import metrics


def make_app():
    app = FastAPI()
    app.middleware("http")(metrics.http_metrics)
    app.add_api_route("/metrics", metrics.metrics_endpoint)

    @app.get("/api/items/{item_id}")
    def item(item_id: int):
        return {"id": item_id}

    return app


def test_metrics_endpoint_exposes_gestureit_metrics():
    metrics.FRAMES.inc()
    metrics.COMMANDS.labels("NEXT").inc()
    with TestClient(make_app()) as client:
        client.get("/api/items/1")
        client.get("/api/items/2")
        client.get("/metrics")
        r = client.get("/metrics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    body = r.text
    for name in ("gestureit_frames_processed_total", "gestureit_frame_processing_seconds_bucket",
                 "gestureit_hand_detected", 'gestureit_gesture_commands_total{action="NEXT"}'):
        assert name in body, name
    # labelled by route template (one series, not one per id), and /metrics does not count itself
    assert 'gestureit_http_requests_total{method="GET",route="/api/items/{item_id}",status="200"} 2.0' in body
    assert 'route="/metrics"' not in body
