"""App-wide singletons (one webcam, one media controller per backend process)."""
from ..vision.media import MediaController
from .camera_worker import CameraWorker

controller = MediaController()
worker = CameraWorker(controller)
