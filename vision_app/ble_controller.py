import argparse
import asyncio
import platform
from time import time

import cv2
import numpy as np
from bleak import BleakClient, BleakScanner

# ----------------------------
# Nordic UART (micro:bit)
# ----------------------------
UART_SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
UART_WRITE   = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # host writes HERE
UART_NOTIFY  = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # host can subscribe here (optional)

# Labels your firmware accepts
ALLOWED = {"open","close","peace","rock","point","bird","gun","ok","paper","scissors","rock_rps"}

# ----------------------------
# Utility: find device
# ----------------------------
async def find_device_by_name(substring: str, timeout: int = 15):
    devs = await BleakScanner.discover(timeout=timeout)
    for d in devs:
        if d.name and substring.lower() in d.name.lower():
            return d
    return None

# ----------------------------
# Sender-only path (no camera)
# ----------------------------
async def run_sender(address: str | None, name: str | None, messages: list[str], eol: str, scan: int = 15):
    if not address:
        dev = await find_device_by_name(name or "micro:bit", scan)
        if not dev:
            print(f"[BLE] Device not found (name contains: {name!r})")
            return
        address = dev.address

    print(f"[BLE] Connecting to {address}…")
    async with BleakClient(address) as client:
        print("[BLE] Connected.")
        try:
            # Log GATT
            svcs = await client.get_services()
            print("\n=== GATT Services ===")
            for s in svcs:
                print(f"- {s.uuid}")
                for ch in s.characteristics:
                    props = ",".join(ch.properties)
                    print(f"    • {ch.uuid}  [{props}]")
            print("=====================\n")
        except Exception:
            pass

        # Resolve UART chars (prefer the ones under UART service if present)
        write_uuid = UART_WRITE
        notify_uuid = UART_NOTIFY
        try:
            for ch in svcs.characteristics:
                if ch.uuid.lower() == UART_WRITE:
                    write_uuid = ch.uuid
                if ch.uuid.lower() == UART_NOTIFY:
                    notify_uuid = ch.uuid
        except Exception:
            pass

        print(f"Resolved UART chars → write: {write_uuid}, notify/indicate: {notify_uuid}")

        # Optional: enable notifications (not required for motion)
        try:
            def _on_notif(_, data: bytearray):
                print(f"[notif] {data!r}")
            if any(c.uuid.lower() == notify_uuid for c in svcs.characteristics):
                await client.start_notify(notify_uuid, _on_notif)
                print(f"Notifications: enabled on {notify_uuid}")
        except Exception:
            pass

        for m in messages:
            payload = (m or "").rstrip() + eol
            print(f"[sent] {payload}")
            await client.write_gatt_char(write_uuid, payload.encode("utf-8"))

# ----------------------------
# Camera pipeline
# ----------------------------
def draw_hud(frame, raw_label, stable_label, stability, ble_state, fps, top_counts):
    h, w = frame.shape[:2]
    y = 22
    cv2.rectangle(frame, (0,0), (w, 70), (0,0,0), -1)
    cv2.putText(frame, f"BLE: {ble_state}", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,255), 2); y += 20
    cv2.putText(frame, f"raw={raw_label or '-'}  stable={stable_label or '-'}  conf={stability:.2f}  FPS={fps:.1f}",
                (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0), 2); y += 20
    top = ", ".join(f"{lab}:{cnt}" for lab, cnt in top_counts)
    cv2.putText(frame, f"top[{top}]", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200,200,255), 2)

from collections import Counter
def topk(window, k=3):
    try:
        return Counter([x for x in window if x]).most_common(k)
    except Exception:
        return []

async def run_camera(address: str | None, name: str | None, eol: str, index: int, fps_target: int,
                     show: bool, probe: bool, bypass: bool, rate_ms: int,
                     window: int, min_streak: int, cooldown: int, ratio: float, scan: int = 15):
    # --- BLE discovery
    if not address:
        dev = await find_device_by_name(name or "micro:bit", scan)
        if not dev:
            print(f"[BLE] Device not found (name contains: {name!r})")
            return
        address = dev.address

    print(f"[BLE] Connecting to {address}…")
    async with BleakClient(address) as client:
        print("[BLE] Connected.")

        # Log GATT (once)
        try:
            svcs = await client.get_services()
            print("\n=== GATT Services ===")
            for s in svcs:
                print(f"- {s.uuid}")
                for ch in s.characteristics:
                    props = ",".join(ch.properties)
                    print(f"    • {ch.uuid}  [{props}]")
            print("=====================\n")
        except Exception:
            svcs = None

        # Resolve UART characteristics
        write_uuid = UART_WRITE
        notify_uuid = UART_NOTIFY
        try:
            if svcs:
                for ch in svcs.characteristics:
                    if ch.uuid.lower() == UART_WRITE:
                        write_uuid = ch.uuid
                    if ch.uuid.lower() == UART_NOTIFY:
                        notify_uuid = ch.uuid
        except Exception:
            pass

        print(f"Resolved UART chars → write: {write_uuid}, notify/indicate: {notify_uuid}")

        # Optional: enable notifications (not needed to move servos)
        try:
            def _on_notif(_, data: bytearray):
                pass
            if svcs and any(c.uuid.lower() == notify_uuid for c in svcs.characteristics):
                await client.start_notify(notify_uuid, _on_notif)
                print(f"Notifications: enabled on {notify_uuid}")
        except Exception:
            pass

        # Probe write (proves BLE path)
        if probe:
            test = ("open" + eol).encode("utf-8")
            print(f"[PROBE] Sending {test!r}")
            await client.write_gatt_char(write_uuid, test)

        # --- Camera open
        backend = cv2.CAP_AVFOUNDATION if platform.system() == "Darwin" else None
        cap = cv2.VideoCapture(index, backend) if backend is not None else cv2.VideoCapture(index)
        cap.set(cv2.CAP_PROP_FPS, fps_target)
        if not cap.isOpened():
            print(f"[CAMERA] Failed to open camera index {index}. On macOS, allow Camera access for Terminal/Python.")
            print("[CAMERA] Try --index 1 (FaceTime) or enable Camera in System Settings > Privacy & Security > Camera.")
            return
        print("[CAMERA] Opened. Entering frame loop…")

        # --- MediaPipe Hands
        import mediapipe as mp
        mp_hands = mp.solutions.hands
        hands = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.5
        )

        # --- Classifier + smoother
        from .gestures import classify
        from .smoother import GestureSmoother, SmootherConfig
        smoother = GestureSmoother(SmootherConfig(window=window, min_streak=min_streak, cooldown=cooldown, ratio=ratio))

        last_t = time()
        last_send_t = 0.0

        while True:
            ok, frame = cap.read()
            if not ok:
                await asyncio.sleep(0.01)
                continue

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = hands.process(rgb)

            raw_label = None
            hand_label = None
            if res.multi_hand_landmarks:
                hand = res.multi_hand_landmarks[0]
                h, w = frame.shape[:2]
                lmks = np.array([[lm.x * w, lm.y * h, lm.z] for lm in hand.landmark], dtype=np.float32)
                if res.multi_handedness and len(res.multi_handedness) > 0:
                    hand_label = res.multi_handedness[0].classification[0].label  # 'Right' or 'Left'
                raw_label = classify(lmks, hand_label)
                if raw_label not in ALLOWED:
                    raw_label = None

            stable, conf, changed = smoother.update(raw_label)

            # Bypass smoother: send every label at a limited rate
            now_t = time()
            if bypass and raw_label:
                if (now_t - last_send_t) * 1000.0 >= rate_ms:
                    payload = (raw_label + eol).encode("utf-8")
                    print(f"[WRITE][bypass] {raw_label}{eol}")
                    await client.write_gatt_char(write_uuid, payload)
                    last_send_t = now_t

            # Normal (smoothed) send on commit
            if changed and stable:
                payload = (stable + eol).encode("utf-8")
                print(f"[WRITE] {stable}{eol}")
                await client.write_gatt_char(write_uuid, payload)

            # HUD
            if show:
                this_t = time()
                fps_now = 1.0 / max(1e-6, this_t - last_t); last_t = this_t
                draw_hud(frame, raw_label, stable or getattr(smoother, "last_sent", None), conf, "connected", fps_now, topk(smoother.window))
                cv2.imshow("Robotic Hand Controller", frame)
                if cv2.waitKey(1) & 0xFF == 27:  # ESC
                    break

        cap.release()
        cv2.destroyAllWindows()

# ----------------------------
# Main entry
# ----------------------------
async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="micro:bit", help="Substring of device name to connect (if no address).")
    ap.add_argument("--address", default=None, help="Exact BLE address/UUID to connect.")
    ap.add_argument("--probe", action="store_true", help="Send a test 'open' once after connect (proves write path).")
    ap.add_argument("--show", action="store_true", help="Display HUD window.")
    ap.add_argument("--eol", default="#", help="Line terminator to append to each command (default '#').")
    ap.add_argument("--send", nargs="*", help="Sender-only mode: send the given words then exit (no camera).")
    # Camera / classifier options
    ap.add_argument("--index", type=int, default=0, help="Camera index (0 or 1 are common on macOS).")
    ap.add_argument("--fps", type=int, default=30, help="Requested camera FPS.")
    ap.add_argument("--bypass-smoother", action="store_true", help="Send every recognized label immediately.")
    ap.add_argument("--rate-ms", type=int, default=300, help="Min ms between writes when bypassing.")
    ap.add_argument("--window", type=int, default=7, help="Smoother window size.")
    ap.add_argument("--min-streak", type=int, default=250, help="Hold time (ms) before commit.")
    ap.add_argument("--cooldown", type=int, default=250, help="Cooldown ms after a commit.")
    ap.add_argument("--ratio", type=float, default=0.6, help="Majority ratio needed (0..1).")
    args = ap.parse_args()

    if args.send is not None:
        await run_sender(args.address, args.name, args.send, args.eol)
    else:
        await run_camera(args.address, args.name, args.eol, args.index, args.fps, args.show, args.probe,
                         args.bypass_smoother, args.rate_ms, args.window, args.min_streak, args.cooldown, args.ratio)

if __name__ == "__main__":
    asyncio.run(main())
