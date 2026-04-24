from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from typing import Optional, Tuple

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from .gestures import classify  # noqa: E402
from .serial_bridge import SerialBridge  # noqa: E402
from .smoother import GestureSmoother, SmootherConfig  # noqa: E402

try:
    import mediapipe as mp
except Exception:  # pragma: no cover
    print("mediapipe is required. pip install mediapipe==0.10.14", file=sys.stderr)
    raise


def setup_logging() -> None:
    root = os.path.abspath(os.path.join(HERE, os.pardir))
    log_dir = os.path.join(root, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "vision.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Camera → gesture → micro:bit serial controller")
    parser.add_argument("--index", type=int, default=int(os.environ.get("CAMERA_INDEX", 0)))
    parser.add_argument("--port", type=str, default=os.environ.get("SERIAL_PORT"))
    parser.add_argument("--baud", type=int, default=int(os.environ.get("BAUDRATE", 115200)))
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--hand", choices=["left", "right", "auto"], default="auto")
    parser.add_argument("--window", type=int, default=7, help="Smoothing window")
    parser.add_argument("--hold-ms", type=int, default=250, help="ms label must hold before commit")
    parser.add_argument("--cooldown-ms", type=int, default=250, help="ms between committed emits")
    parser.add_argument("--ratio", type=float, default=0.6, help="Majority ratio required (0..1)")
    args = parser.parse_args(argv)

    if not args.port:
        parser.error("Missing --port (or set SERIAL_PORT env var)")
    return args


def pick_hand(results, preference: str = "auto") -> Optional[Tuple[object, str]]:
    if not results.multi_hand_landmarks:
        return None
    pairs = []
    if results.multi_handedness:
        for lm, hd in zip(results.multi_hand_landmarks, results.multi_handedness):
            label = hd.classification[0].label
            pairs.append((lm, label))
    else:
        return (results.multi_hand_landmarks[0], "Right")

    if preference == "auto":
        for lm, label in pairs:
            if label == "Right":
                return (lm, label)
        return pairs[0]
    elif preference == "right":
        for lm, label in pairs:
            if label == "Right":
                return (lm, label)
    elif preference == "left":
        for lm, label in pairs:
            if label == "Left":
                return (lm, label)
    return pairs[0] if pairs else None


def lmks_to_pixels(lm_obj, frame_w: int, frame_h: int) -> np.ndarray:
    lm = lm_obj.landmark
    arr = np.zeros((21, 3), dtype=np.float32)
    for i in range(21):
        arr[i, 0] = lm[i].x * frame_w
        arr[i, 1] = lm[i].y * frame_h
        arr[i, 2] = lm[i].z
    return arr


def draw_hud(img, text: str, fps: float, status: str, stability: float) -> None:
    h, w = img.shape[:2]
    cv2.rectangle(img, (8, 8), (w - 8, 80), (0, 0, 0), thickness=-1)
    cv2.putText(img, f"Gesture: {text}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
    cv2.putText(
        img,
        f"Serial: {status}",
        (20, 70),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 0),
        2,
    )
    cv2.putText(
        img,
        f"FPS: {fps:.1f}",
        (w - 160, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2,
    )
    cv2.putText(
        img,
        f"Stability: {int(stability*100)}%",
        (w - 220, 70),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (200, 200, 255),
        2,
    )


def main(argv: Optional[list[str]] = None) -> int:
    setup_logging()
    log = logging.getLogger("main")
    args = parse_args(argv)

    bridge = SerialBridge(args.port, baudrate=args.baud, timeout_s=0.5)
    try:
        bridge.connect()
    except Exception as e:
        log.warning("Initial serial connect failed: %s (will retry on send)", e)

    cap = cv2.VideoCapture(args.index)
    cap.set(cv2.CAP_PROP_FPS, float(args.fps))

    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(
        model_complexity=1,
        max_num_hands=2,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    smoother = GestureSmoother(
        SmootherConfig(
            window=args.window,
            min_streak=args.hold_ms,
            cooldown=args.cooldown_ms,
            ratio=args.ratio,
        )
    )

    last = time.time()

    while True:
        ok, frame = cap.read()
        if not ok:
            log.error("Camera read failed")
            break
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb)

        raw_label = None
        handed_label = None
        if results and results.multi_hand_landmarks:
            picked = pick_hand(results, preference=args.hand)
            if picked is not None:
                lm_obj, handed_label = picked
                pix = lmks_to_pixels(lm_obj, w, h)
                raw_label = classify(pix, handed_label)
                mp.solutions.drawing_utils.draw_landmarks(frame, lm_obj, mp_hands.HAND_CONNECTIONS)

        stable, confidence, changed = smoother.update(raw_label)
        emit = stable if changed else None
        serial_status = "open" if bridge.is_open() else "closed"

        now = time.time()
        dt = now - last
        fps = 1.0 / dt if dt > 0 else 0.0
        last = now

        if args.show:
            label_text = emit if emit is not None else (raw_label if raw_label else "none")
            draw_hud(frame, label_text, fps, serial_status, confidence)
            cv2.imshow("Robotic Hand Controller", frame)

        if emit is not None:
            bridge.send_command(emit)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break

        if args.fps > 0:
            time.sleep(max(0.0, (1.0 / args.fps) - (time.time() - now)))

    cap.release()
    cv2.destroyAllWindows()
    bridge.close()
    hands.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
