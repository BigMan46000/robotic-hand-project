from __future__ import annotations

import time
from collections import Counter, deque
from typing import Dict, Optional, Tuple

import numpy as np

# MediaPipe landmark indices
WRIST = 0
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20

VALID_GESTURES = {"open", "close", "peace", "rock", "thumbs", "point"}


def _infer_right_hand(lmks: np.ndarray) -> bool:
    # Heuristic: index MCP is to the right of pinky MCP for a right hand facing the camera.
    return bool(lmks[INDEX_MCP, 0] > lmks[PINKY_MCP, 0])


def fingers_up_from_landmarks(
    lmks: np.ndarray,
    handedness: Optional[str] = None,
    thumb_horiz_thresh: float = 0.02,
) -> Tuple[int, Dict[str, bool]]:
    """
    Args:
        lmks: (21,3) landmarks in PIXELS (x,y,z). y grows DOWN (OpenCV image coords).
        handedness: "Right"/"Left" if known (from MediaPipe). If None, infer roughly.
        thumb_horiz_thresh: fraction of hand-size for thumb horizontal test.
    Returns:
        (count, dict)
    """
    assert isinstance(lmks, np.ndarray) and lmks.shape[0] == 21, "Expected (21,3) landmarks"

    if handedness is None:
        handedness = "Right" if _infer_right_hand(lmks) else "Left"

    # Hand scale: distance wrist->middle MCP
    size = float(np.linalg.norm(lmks[WRIST, :2] - lmks[MIDDLE_MCP, :2]) + 1e-6)
    th = max(thumb_horiz_thresh * size, 2.0)

    status: Dict[str, bool] = {}

    # Thumb: horizontal check depends on handedness
    tip_x, mcp_x = float(lmks[THUMB_TIP, 0]), float(lmks[THUMB_MCP, 0])
    if handedness == "Right":
        status["thumb"] = (tip_x - mcp_x) > th
    else:
        status["thumb"] = (mcp_x - tip_x) > th

    # Other fingers: "up" if TIP above PIP (smaller y => higher on image)
    status["index"] = lmks[INDEX_TIP, 1] < lmks[INDEX_PIP, 1]
    status["middle"] = lmks[MIDDLE_TIP, 1] < lmks[MIDDLE_PIP, 1]
    status["ring"] = lmks[RING_TIP, 1] < lmks[RING_PIP, 1]
    status["pinky"] = lmks[PINKY_TIP, 1] < lmks[PINKY_PIP, 1]

    return int(sum(status.values())), status


def _map_fingers_to_gesture(status: Dict[str, bool]) -> Optional[str]:
    thumb, index, middle, ring, pinky = (
        status["thumb"],
        status["index"],
        status["middle"],
        status["ring"],
        status["pinky"],
    )

    # Priority order to avoid ambiguity
    if thumb and not (index or middle or ring or pinky):
        return "thumbs"
    if index and not (thumb or middle or ring or pinky):
        return "point"
    if index and middle and not ring and not pinky and not thumb:
        return "peace"
    if index and pinky and not middle and not ring and not thumb:
        return "rock"
    if all([thumb, index, middle, ring, pinky]):
        return "open"
    if not any([thumb, index, middle, ring, pinky]):
        return "close"
    return None


def infer_gesture(
    lmks: np.ndarray,
    handedness: Optional[str] = None,
    thumb_horiz_thresh: float = 0.02,
) -> Optional[str]:
    """
    Return one of: 'open','close','peace','rock','thumbs','point' or None.
    """
    _, status = fingers_up_from_landmarks(lmks, handedness, thumb_horiz_thresh)
    return _map_fingers_to_gesture(status)


class GestureSmoother:
    """
    Majority-vote window + debounce.
    - Push per-frame raw labels (or None).
    - When a label dominates the window AND debounce time has elapsed, emit it once.
    """

    def __init__(self, window: int = 5, emit_threshold: float = 0.6, debounce_ms: int = 300):
        self.window = max(1, int(window))
        self.emit_threshold = float(emit_threshold)
        self.debounce_ms = int(debounce_ms)
        self.buf: deque[Optional[str]] = deque(maxlen=self.window)
        self.last_emit: Optional[str] = None
        self.last_emit_ts: float = 0.0

    def push(self, label: Optional[str]) -> Optional[str]:
        now = time.time() * 1000.0
        self.buf.append(label)

        # Count only non-None labels
        labels = [x for x in self.buf if x is not None]
        if not labels:
            return None

        common, count = Counter(labels).most_common(1)[0]
        frac = count / max(1, len(self.buf))

        if (
            frac >= self.emit_threshold
            and common is not None
            and (self.last_emit != common or (now - self.last_emit_ts) >= self.debounce_ms)
        ):
            self.last_emit = common
            self.last_emit_ts = now
            return common
        return None

    def stability(self) -> float:
        labels = [x for x in self.buf if x is not None]
        if not labels:
            return 0.0
        _, count = Counter(labels).most_common(1)[0]
        return count / max(1, len(self.buf))
