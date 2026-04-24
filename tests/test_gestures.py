import math
import random
import numpy as np
import pytest

# Import project classifier
from vision_app.gestures import classify

# ----- helpers to synthesize 21 landmarks in pixel coords (x,y,z) -----
# We'll create a crude hand model in a 640x480 frame: y grows DOWN (as in OpenCV).
# "Up" for a finger = tip y < pip y. Thumb "up" = lateral offset from MCP.

WRIST = 0
TH_CMC, TH_MCP, TH_IP, TH_TIP = 1, 2, 3, 4
IX_MCP, IX_PIP, IX_DIP, IX_TIP = 5, 6, 7, 8
MD_MCP, MD_PIP, MD_DIP, MD_TIP = 9, 10, 11, 12
RG_MCP, RG_PIP, RG_DIP, RG_TIP = 13, 14, 15, 16
PK_MCP, PK_PIP, PK_DIP, PK_TIP = 17, 18, 19, 20

def base_skeleton(cx=320, cy=260, scale=120):
    lm = np.zeros((21,3), dtype=np.float32)
    # Wrist and MCP row
    lm[WRIST,:2]  = (cx, cy+0.4*scale)
    lm[IX_MCP,:2] = (cx-0.2*scale, cy)
    lm[MD_MCP,:2] = (cx,            cy)
    lm[RG_MCP,:2] = (cx+0.2*scale,  cy)
    lm[PK_MCP,:2] = (cx+0.4*scale,  cy)
    # Thumb MCP/CMC near wrist
    lm[TH_MCP,:2] = (cx-0.45*scale, cy+0.1*scale)
    lm[TH_CMC,:2] = (cx-0.5*scale,  cy+0.15*scale)
    # PIP/DIP/TIP default = down (folded) near MCP line
    for mcp,pip,dip,tip in [(IX_MCP,IX_PIP,IX_DIP,IX_TIP),
                            (MD_MCP,MD_PIP,MD_DIP,MD_TIP),
                            (RG_MCP,RG_PIP,RG_DIP,RG_TIP),
                            (PK_MCP,PK_PIP,PK_DIP,PK_TIP)]:
        x,y = lm[mcp,:2]
        lm[pip,:2] = (x, y+0.1*scale)
        lm[dip,:2] = (x, y+0.2*scale)
        lm[tip,:2] = (x, y+0.3*scale)
    # Thumb IP/TIP default = down and inward
    tx,ty = lm[TH_MCP,:2]
    lm[TH_IP,:2]  = (tx-0.05*scale, ty+0.05*scale)
    lm[TH_TIP,:2] = (tx-0.1*scale,  ty+0.1*scale)
    return lm

def set_finger_up(lm, mcp, pip, dip, tip, amount=0.35):
    x,y = lm[mcp,:2]
    lm[pip,:2] = (x, y-amount*0.5*100)  # raise PIP and TIP above MCP
    lm[dip,:2] = (x, y-amount*0.8*100)
    lm[tip,:2] = (x, y-amount*1.1*100)

def set_thumb_up(lm, right=True, amount=0.35):
    # move tip laterally relative to MCP
    mcp_x, mcp_y = lm[TH_MCP,:2]
    dx = amount*100 if right else -amount*100
    lm[TH_IP,:2]  = (mcp_x + 0.5*dx, mcp_y-0.05*100)
    lm[TH_TIP,:2] = (mcp_x + 1.0*dx, mcp_y-0.10*100)

def jitter(lm, px_noise=3.0, scale_jit=0.05, rot_deg=5):
    # scale
    s = 1.0 + random.uniform(-scale_jit, scale_jit)
    arr = lm.copy()
    arr[:,:2] = (arr[:,:2] - arr[WRIST,:2]) * s + arr[WRIST,:2]
    # rotate around center
    ang = math.radians(random.uniform(-rot_deg, rot_deg))
    c,sn = math.cos(ang), math.sin(ang)
    cx,cy = arr[WRIST,:2]
    xy = arr[:,:2] - (cx,cy)
    rx =  xy[:,0]*c - xy[:,1]*sn
    ry =  xy[:,0]*sn + xy[:,1]*c
    arr[:,:2] = np.column_stack([rx,ry]) + (cx,cy)
    # noise
    arr[:,:2] += np.random.randn(*arr[:,:2].shape)*px_noise
    return arr

# map canonical → acceptable labels (allowing aliases your firmware understands)
EXPECTED = {
    "open": {"open","paper"},
    "close": {"close","rock_rps"},
    "peace": {"peace","scissors"},
    "rock": {"rock"},
    "point": {"point"},
    "bird": {"bird"},
    "gun": {"gun"},
    "ok": {"ok"},
}

def synthesize(gesture, right=True):
    lm = base_skeleton()
    if gesture == "open":
        for (mcp,pip,dip,tip) in [(IX_MCP,IX_PIP,IX_DIP,IX_TIP),
                                  (MD_MCP,MD_PIP,MD_DIP,MD_TIP),
                                  (RG_MCP,RG_PIP,RG_DIP,RG_TIP),
                                  (PK_MCP,PK_PIP,PK_DIP,PK_TIP)]:
            set_finger_up(lm,mcp,pip,dip,tip)
        set_thumb_up(lm, right=right)
    elif gesture == "close":
        # all folded (default)
        pass
    elif gesture == "peace":
        set_finger_up(lm, IX_MCP, IX_PIP, IX_DIP, IX_TIP)
        set_finger_up(lm, MD_MCP, MD_PIP, MD_DIP, MD_TIP)
        # others down
    elif gesture == "rock":
        set_finger_up(lm, IX_MCP, IX_PIP, IX_DIP, IX_TIP)
        set_finger_up(lm, PK_MCP, PK_PIP, PK_DIP, PK_TIP)
    elif gesture == "point":
        set_finger_up(lm, IX_MCP, IX_PIP, IX_DIP, IX_TIP)
    elif gesture == "bird":
        set_finger_up(lm, MD_MCP, MD_PIP, MD_DIP, MD_TIP)
    elif gesture == "gun":
        set_finger_up(lm, IX_MCP, IX_PIP, IX_DIP, IX_TIP)
        set_thumb_up(lm, right=right)
    elif gesture == "ok":
        # index & thumb tips meet, other three up
        set_finger_up(lm, MD_MCP, MD_PIP, MD_DIP, MD_TIP)
        set_finger_up(lm, RG_MCP, RG_PIP, RG_DIP, RG_TIP)
        set_finger_up(lm, PK_MCP, PK_PIP, PK_DIP, PK_TIP)
        ix_tip = lm[IX_TIP,:2]
        th_mcp = lm[TH_MCP,:2]
        # bring thumb tip close to index tip
        lm[TH_TIP,:2] = ix_tip + np.array([-5.0, -5.0], dtype=np.float32)
        lm[TH_IP,:2]  = (lm[TH_TIP,:2] + th_mcp)/2
        # index tip slightly lowered to "touch"
        lm[IX_TIP,:2] = lm[TH_TIP,:2] + np.array([2.0, 2.0], dtype=np.float32)
    else:
        raise ValueError(gesture)
    return lm

@pytest.mark.parametrize("gesture", list(EXPECTED.keys()))
def test_classifier_accuracy_per_gesture(gesture, trials: int = 80, max_fail_frac: float = 0.05):
    """Jittered synthetic samples must classify ≥95% correctly per gesture."""
    ok = 0
    labels = EXPECTED[gesture]
    for _ in range(trials):
        right = random.choice([True, False])
        lm = synthesize(gesture, right=right)
        lm = jitter(lm, px_noise=3.0, scale_jit=0.08, rot_deg=8)
        # Mediapipe provides handedness; we pass a simple string for thresholding thumb
        hflag = "Right" if right else "Left"
        out = classify(lm, hflag)
        if out in labels:
            ok += 1
    acc = ok / trials
    assert acc >= 1.0 - max_fail_frac, f"{gesture} acc={acc:.2f} < target"
