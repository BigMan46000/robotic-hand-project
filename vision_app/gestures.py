"""
Gesture classifier for robotic-hand-project.

Emits labels your micro:bit firmware understands:
  open, close, peace, rock, point, bird, gun, ok
Optionally emits RPS aliases:
  paper (open), scissors (peace), rock_rps (close)
"""
from __future__ import annotations
from typing import Optional, Dict
import numpy as np

# MediaPipe landmark indices
WRIST = 0
TH_CMC, TH_MCP, TH_IP, TH_TIP = 1, 2, 3, 4
IX_MCP, IX_PIP, IX_DIP, IX_TIP = 5, 6, 7, 8
MD_MCP, MD_PIP, MD_DIP, MD_TIP = 9, 10, 11, 12
RG_MCP, RG_PIP, RG_DIP, RG_TIP = 13, 14, 15, 16
PK_MCP, PK_PIP, PK_DIP, PK_TIP = 17, 18, 19, 20

# --- Tunables ---
EMIT_RPS_ALIASES = True   # False → emit only canonical labels
V_MARGIN_FRAC    = 0.12   # vertical margin fraction (y grows down)
V_MARGIN_MIN_PX  = 8.5    # min vertical margin (px)
H_MARGIN_FRAC    = 0.12   # thumb lateral margin fraction
H_MARGIN_MIN_PX  = 7.0    # min lateral margin (px)
DOWN_EXTRA_FRAC  = 0.60   # “down” uses (1+this)*V_MARGIN (stricter)
OK_TIP_GAP_FRAC  = 0.30   # thumb–index tip gap for OK
OK_AUX_MIN_UP    = 2      # need ≥2 of {middle, ring, pinky} up for OK
GUN_STRONG_FRAC  = 0.40   # strong thumb-out for gun (avoid stealing point)
GUN_STRONG_MINPX = 20.0

def _infer_right_hand(lmks: np.ndarray) -> bool:
    return bool(lmks[IX_MCP, 0] > lmks[PK_MCP, 0])

def _size_norm(lmks: np.ndarray) -> float:
    # wrist ↔ middle MCP distance as a crude hand scale
    return float(np.linalg.norm(lmks[WRIST, :2] - lmks[MD_MCP, :2]) + 1e-6)

def _tip_dist(lmks: np.ndarray, a: int, b: int) -> float:
    return float(np.linalg.norm(lmks[a, :2] - lmks[b, :2]))

def _fingers_up_down(lmks: np.ndarray, handedness: Optional[str]) -> Dict[str, Dict[str, bool]]:
    scale = _size_norm(lmks)
    v_margin = max(V_MARGIN_FRAC * scale, V_MARGIN_MIN_PX)
    h_margin = max(H_MARGIN_FRAC * scale, H_MARGIN_MIN_PX)
    v_down_margin = v_margin * (1.0 + DOWN_EXTRA_FRAC)

    if handedness:
        right = handedness.lower().startswith("r")
    else:
        right = _infer_right_hand(lmks)

    # Thumb (lateral test with margin)
    th_tip_x, th_mcp_x = lmks[TH_TIP, 0], lmks[TH_MCP, 0]
    thumb_dx = (th_tip_x - th_mcp_x) if right else (th_mcp_x - th_tip_x)
    thumb_up = thumb_dx > h_margin

    def up(tip, pip) -> bool:
        # tip clearly ABOVE pip (remember: y smaller is up)
        return (lmks[pip, 1] - lmks[tip, 1]) > v_margin

    def down(tip, pip) -> bool:
        # tip clearly BELOW pip (stricter to resist jitter)
        return (lmks[tip, 1] - lmks[pip, 1]) > v_down_margin

    return {
        "thumb": {"up": thumb_up, "dx": thumb_dx},
        "index": {"up": up(IX_TIP, IX_PIP), "down": down(IX_TIP, IX_PIP)},
        "middle":{"up": up(MD_TIP, MD_PIP), "down": down(MD_TIP, MD_PIP)},
        "ring":  {"up": up(RG_TIP, RG_PIP), "down": down(RG_TIP, RG_PIP)},
        "pinky": {"up": up(PK_TIP, PK_PIP), "down": down(PK_TIP, PK_PIP)},
    }

def classify(lmks: np.ndarray, handedness: Optional[str] = None) -> Optional[str]:
    """
    Args:
        lmks: (21,3) np.ndarray, pixel coords (x,y,z), y grows DOWN.
        handedness: 'Right' or 'Left' if available.
    Returns:
        One of: open, close, peace, rock, point, bird, gun, ok
        (or RPS aliases), or None if uncertain.
    """
    assert lmks.shape[0] == 21, "Expected 21 landmarks"

    f = _fingers_up_down(lmks, handedness)
    t_up, t_dx = f["thumb"]["up"], f["thumb"]["dx"]
    i_up, i_down = f["index"]["up"],  f["index"]["down"]
    m_up, m_down = f["middle"]["up"], f["middle"]["down"]
    r_up, r_down = f["ring"]["up"],   f["ring"]["down"]
    p_up, p_down = f["pinky"]["up"],  f["pinky"]["down"]

    def label_open():
        return "paper" if EMIT_RPS_ALIASES else "open"
    def label_close():
        return "rock_rps" if EMIT_RPS_ALIASES else "close"

    # --- Primary shapes ---
    if i_up and m_up and r_up and p_up and t_up:
        return label_open()

    if (not i_up) and (not m_up) and (not r_up) and (not p_up) and (not t_up):
        return label_close()

    if i_up and m_up and (not r_up) and (not p_up):
        return "scissors" if EMIT_RPS_ALIASES else "peace"

    if i_up and (not m_up) and (not r_up) and p_up:
        return "rock"

    # GUN first, but require a STRONG thumb-out to avoid stealing POINT by jitter
    gun_strong = t_up and (t_dx > max(GUN_STRONG_FRAC * _size_norm(lmks), GUN_STRONG_MINPX))
    if i_up and gun_strong and m_down and r_down and p_down:
        return "gun"

    # Robust POINT:
    #  - index up
    #  - none of {middle, ring, pinky} are up
    #  - at least 2 of {middle, ring, pinky} are strongly down (tolerate 1 borderline)
    if i_up and (not m_up) and (not r_up) and (not p_up):
        return "point"

    # BIRD: middle only up (others down)
    if (not i_up) and m_up and r_down and p_down:
        return "bird"

    # OK: thumb–index tips close AND at least two of {middle,ring,pinky} up
    tip_gap = _tip_dist(lmks, TH_TIP, IX_TIP)
    aux_up_count = int(m_up) + int(r_up) + int(p_up)
    if tip_gap < OK_TIP_GAP_FRAC * _size_norm(lmks) and aux_up_count >= OK_AUX_MIN_UP:
        return "ok"

    # --- Fallbacks ---
    up_count = int(i_up) + int(m_up) + int(r_up) + int(p_up) + int(t_up)
    if up_count >= 4:
        return label_open()
    if up_count <= 1:
        return label_close()

    return None
