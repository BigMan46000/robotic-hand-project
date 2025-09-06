# Thin shim so tests can import infer_gesture without relative imports weirdness
from gestures import infer_gesture  # re-export
from vision_app_path_hack import ensure_path  # noqa: F401

__all__ = ["infer_gesture"]
