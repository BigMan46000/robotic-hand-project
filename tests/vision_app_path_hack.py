# Helper to ensure tests can import from vision-app without packaging
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
VISION = os.path.join(ROOT, os.pardir, "vision-app")
if VISION not in sys.path:
    sys.path.insert(0, VISION)


def ensure_path():  # noqa: D401
    return True
