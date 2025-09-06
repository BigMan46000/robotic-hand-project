"""
Minimal stub to satisfy Phase 0 checks.
Real BLE controller will be implemented in Phase 1/4.
"""

import os

# Nordic UART Service (micro:bit Bluetooth UART)
NUS_SERVICE = os.environ.get("NUS_SERVICE", "6e400001-b5a3-f393-e0a9-e50e24dcca9e")
# TX = write characteristic (host -> micro:bit)
NUS_TX_CHAR = os.environ.get("NUS_TX_CHAR", "6e400002-b5a3-f393-e0a9-e50e24dcca9e")
# RX = notify/indicate (micro:bit -> host)
NUS_RX_CHAR = os.environ.get("NUS_RX_CHAR", "6e400003-b5a3-f393-e0a9-e50e24dcca9e")

VALID = ("open", "close", "peace", "rock", "thumbs", "point")


def main() -> int:
    print("ble_controller.py stub OK (Phase 0).")
    print("Service:", NUS_SERVICE)
    print("TX:", NUS_TX_CHAR, "RX:", NUS_RX_CHAR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
