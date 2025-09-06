import numpy as np
from vision_app_imports import infer_gesture  # shim to import from vision-app
from vision_app_path_hack import ensure_path  # noqa: F401

# ---- Helpers to synthesize landmarks -----------------------------------------
WRIST = 0
THUMB_MCP, THUMB_TIP = 2, 4
INDEX_PIP, INDEX_TIP = 6, 8
MIDDLE_PIP, MIDDLE_TIP = 10, 12
RING_PIP, RING_TIP = 14, 16
PINKY_PIP, PINKY_TIP = 18, 20
INDEX_MCP, PINKY_MCP = 5, 17


def make_hand(
    thumb_up=False,
    index_up=False,
    middle_up=False,
    ring_up=False,
    pinky_up=False,
    right=True,
):
    lm = np.zeros((21, 3), dtype=np.float32)
    # Base points
    lm[WRIST, :2] = (100, 200)
    lm[INDEX_MCP, 0] = 130
    lm[PINKY_MCP, 0] = 70

    # Thumb: horizontal (x) check
    lm[THUMB_MCP, 0] = 90 if right else 110
    lm[THUMB_TIP, 0] = (
        (lm[THUMB_MCP, 0] + (12 if right else -12))
        if thumb_up
        else (lm[THUMB_MCP, 0] - (12 if right else -12))
    )
    lm[THUMB_MCP, 1] = 130
    lm[THUMB_TIP, 1] = 125

    def set_finger(pip, tip, up):
        base_y = 120
        lm[pip, 1] = base_y
        lm[tip, 1] = base_y - 20 if up else base_y + 20
        lm[pip, 0] = 120
        lm[tip, 0] = 120

    set_finger(INDEX_PIP, INDEX_TIP, index_up)
    set_finger(MIDDLE_PIP, MIDDLE_TIP, middle_up)
    set_finger(RING_PIP, RING_TIP, ring_up)
    set_finger(PINKY_PIP, PINKY_TIP, pinky_up)
    return lm


# ---- Tests --------------------------------------------------------------------


def test_open():
    lm = make_hand(True, True, True, True, True)
    assert infer_gesture(lm, "Right") == "open"


def test_close():
    lm = make_hand(False, False, False, False, False)
    assert infer_gesture(lm, "Right") == "close"


def test_peace():
    lm = make_hand(False, True, True, False, False)
    assert infer_gesture(lm, "Right") == "peace"


def test_rock():
    lm = make_hand(False, True, False, False, True)
    assert infer_gesture(lm, "Right") == "rock"


def test_thumbs():
    lm = make_hand(True, False, False, False, False)
    assert infer_gesture(lm, "Right") == "thumbs"


def test_point():
    lm = make_hand(False, True, False, False, False)
    assert infer_gesture(lm, "Right") == "point"
