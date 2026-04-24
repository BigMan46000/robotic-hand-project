"""
Synthetic MediaPipe-style landmarks for six gestures:
open, close, peace, rock, thumbs, point

We build a simple 2D hand model:
- y grows DOWN (image coordinates)
- Fingers "up" => TIP.y < PIP.y (clearly above)
- Fingers "down" (curled) => TIP.y > PIP.y (below)
- Thumb "up" => TIP.x relative to MCP depends on handedness (Right: >, Left: <)
"""

from __future__ import annotations
from typing import Tuple, List
import numpy as np

# MediaPipe indices
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20
WRIST = 0

FINGERS = {
    "thumb": (THUMB_MCP, THUMB_PIP := THUMB_IP, THUMB_DIP := THUMB_IP, THUMB_TIP),
    "index": (INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP),
    "middle": (MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP),
    "ring": (RING_MCP, RING_PIP, RING_DIP, RING_TIP),
    "pinky": (PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP),
}

def _noise(sigma: float = 2.0, size: Tuple[int, ...] = (21, 2)) -> np.ndarray:
    return np.random.normal(0.0, sigma, size=size)

def _base_hand(right: bool = True, scale: float = 1.0) -> np.ndarray:
    """
    Returns (21,3) zeros-filled landmarks; x,y will be placed by fingers.
    We'll start with a palm rectangle and lay MCPs left->right for Right hand.
    """
    lm = np.zeros((21, 3), dtype=np.float32)
    # Palm anchor points
    palm_x = 200.0
    palm_y = 300.0
    spread = 22.0 * scale

    # MCP x-positions; for RIGHT hand, index to the RIGHT of pinky
    if right:
        xs = [palm_x - 2*spread, palm_x - spread, palm_x, palm_x + spread, palm_x + 2*spread]
    else:
        xs = [palm_x + 2*spread, palm_x + spread, palm_x, palm_x - spread, palm_x - 2*spread]
    mcp_ids = [INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP]
    # Place wrist and MCPs
    lm[WRIST, :2] = [palm_x, palm_y + 40*scale]
    lm[INDEX_MCP, :2]  = [xs[1 if right else 3], palm_y]
    lm[MIDDLE_MCP, :2] = [xs[2], palm_y]
    lm[RING_MCP, :2]   = [xs[3 if right else 1], palm_y]
    lm[PINKY_MCP, :2]  = [xs[4 if right else 0], palm_y]
    # Thumb MCP near wrist
    lm[THUMB_MCP, :2]  = [xs[0], palm_y + 10*scale]
    lm[THUMB_CMC, :2]  = lm[THUMB_MCP, :2]

    return lm

def _place_finger(lm: np.ndarray, finger: str, up: bool, right: bool, scale: float = 1.0):
    mcp, pip, dip, tip = FINGERS[finger]
    x_mcp, y_mcp = lm[mcp, 0], lm[mcp, 1]
    # vertical deltas
    up_len = 60.0 * scale
    pip_len = 40.0 * scale

    if finger == "thumb":
        # Horizontal test
        dx_ext = 60.0 * scale
        dx_curl = -10.0 * scale
        if right:
            tip_x = x_mcp + (dx_ext if up else dx_curl)
        else:
            tip_x = x_mcp - (dx_ext if up else dx_curl)
        # y stays near mcp with slight bend
        lm[pip, :2] = [x_mcp + (tip_x - x_mcp) * 0.4, y_mcp - 5.0 * scale]
        lm[dip, :2] = [x_mcp + (tip_x - x_mcp) * 0.7, y_mcp - 7.0 * scale]
        lm[tip, :2] = [tip_x, y_mcp - 10.0 * scale]
        return

    # Non-thumb: up means TIP above PIP; down means TIP below PIP
    if up:
        y_pip = y_mcp - pip_len
        y_tip = y_mcp - up_len
    else:
        y_pip = y_mcp - 10.0 * scale
        y_tip = y_mcp + 30.0 * scale  # below PIP (curled)
    # Small lateral offsets to look natural
    x_off = {
        "index": 0.0, "middle": 2.0*scale, "ring": -2.0*scale, "pinky": -3.0*scale
    }[finger]
    lm[pip, :2] = [x_mcp + x_off, y_pip]
    lm[dip, :2] = [x_mcp + x_off, (y_pip + y_tip) / 2.0]
    lm[tip, :2] = [x_mcp + x_off, y_tip]

def synth_landmarks(label: str, right: bool = True, noise_sigma: float = 2.0, scale: float = 1.0) -> Tuple[np.ndarray, str]:
    """
    Build a synthetic hand for a given gesture label.
    Returns (landmarks(21,3), handedness_str)
    """
    label = label.lower()
    lm = _base_hand(right=right, scale=scale)

    # Map gesture -> which fingers are "up"
    up_map = {
        "open":   dict(thumb=True,  index=True,  middle=True,  ring=True,  pinky=True),
        "close":  dict(thumb=False, index=False, middle=False, ring=False, pinky=False),
        "peace":  dict(thumb=False, index=True,  middle=True,  ring=False, pinky=False),
        "rock":   dict(thumb=False, index=True,  middle=False, ring=False, pinky=True),
        "thumbs": dict(thumb=True,  index=False, middle=False, ring=False, pinky=False),
        "point":  dict(thumb=False, index=True,  middle=False, ring=False, pinky=False),
    }
    if label not in up_map:
        raise ValueError(f"unknown label: {label}")

    up = up_map[label]
    for f in ["thumb", "index", "middle", "ring", "pinky"]:
        _place_finger(lm, f, up[f], right=right, scale=scale)

    # Add PIP landmarks for all (some already placed)
    # Already set in _place_finger; ensure DIP/TIP exist for all fingers
    # (done above)

    # Add light noise
    lm[:, :2] += _noise(noise_sigma, (21, 2))

    handed = "Right" if right else "Left"
    return lm, handed
