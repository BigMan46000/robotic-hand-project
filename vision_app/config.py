BLE_NAME = "BBC micro:bit"  # Default BLE device name (override with --name)
BLE_EOL = "#"  # micro:bit expects commands to end with this
CAM_INDEX = 0  # Default camera index
FPS_CAP = 24  # Cap FPS to reduce latency/CPU
STABILITY_FRAMES = 5  # Frames of same gesture before emit
COOLDOWN_MS = 400  # Minimum ms between same-label emits
ALLOWED = ("open", "close", "peace", "rock", "thumbs", "point")
