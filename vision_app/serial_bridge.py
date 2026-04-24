# mypy: ignore-errors
"""
SerialBridge: reliable USB serial writer for micro:bit gesture control.

Usage (CLI):
  python -m vision_app.serial_bridge --port /dev/tty.usbmodem1101 --cmd open
  python vision-app/serial_bridge.py --port /dev/tty.usbmodem1101 --cmd peace

Environment (optional via .env in vision-app/):
  SERIAL_PORT=/dev/tty.usbmodem1101
  BAUDRATE=115200

Valid commands:
  open, close, peace, rock, point, bird, gun, ok
  plus optional aliases paper, scissors, rock_rps
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from typing import Optional

try:
    import serial  # pyserial
    from serial import SerialException
except Exception:  # pragma: no cover
    print("pyserial is required. pip install pyserial", file=sys.stderr)
    raise

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None  # optional


VALID_GESTURES = {
    "open",
    "close",
    "peace",
    "rock",
    "point",
    "bird",
    "gun",
    "ok",
    "paper",
    "scissors",
    "rock_rps",
}


def _setup_logging() -> None:
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "..", "logs")
    # Normalize path (vision-app/.. -> project root)
    log_dir = os.path.abspath(log_dir)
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


class SerialBridge:
    """
    Thin wrapper around pyserial with validation, newline termination, and reconnects.
    """

    def __init__(self, port: str, baudrate: int = 115200, timeout_s: float = 0.5) -> None:
        self.port = port
        self.baudrate = int(baudrate)
        self.timeout_s = float(timeout_s)
        self._ser: Optional[serial.Serial] = None
        self._log = logging.getLogger(self.__class__.__name__)

    def connect(self) -> None:
        self.close()
        try:
            self._ser = serial.Serial(self.port, self.baudrate, timeout=self.timeout_s)
            # Give micro:bit a brief moment after opening the port
            time.sleep(0.1)
            self._log.info("Serial connected: %s @ %d", self.port, self.baudrate)
        except SerialException as e:
            self._ser = None
            self._log.error("Serial connect failed: %s | %s", self.port, e)
            raise

    def is_open(self) -> bool:
        return bool(self._ser and self._ser.is_open)

    def close(self) -> None:
        if self._ser:
            try:
                self._ser.close()
                self._log.info("Serial closed: %s", self.port)
            except Exception as e:  # pragma: no cover
                self._log.warning("Error closing serial: %s", e)
            finally:
                self._ser = None

    def _ensure_connected(self) -> None:
        if not self.is_open():
            self._log.info("Serial not open, attempting reconnect...")
            self.connect()

    def send_command(self, cmd: str) -> bool:
        """
        Send a validated gesture command with newline termination.
        Returns True if write succeeds.
        """
        if not isinstance(cmd, str):
            raise TypeError("cmd must be a string")
        msg = cmd.strip().lower()
        if msg not in VALID_GESTURES:
            self._log.warning("Ignored invalid command: %r", msg)
            return False

        self._ensure_connected()
        if not self._ser:
            self._log.error("Cannot send; serial unavailable")
            return False

        payload = (msg + "\n").encode("utf-8")
        try:
            n = self._ser.write(payload)
            self._ser.flush()
            ok = n == len(payload)
            if ok:
                self._log.info("Sent command: %s", msg)
            else:
                self._log.error("Partial write: wrote %d of %d bytes", n, len(payload))
            return ok
        except SerialException as e:
            self._log.error("Write failed (%s). Marking closed.", e)
            try:
                self._ser.close()
            except Exception:
                pass
            self._ser = None
            return False


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    if load_dotenv:
        # Load .env from vision-app directory if present
        here = os.path.dirname(os.path.abspath(__file__))
        env_path = os.path.join(here, ".env")
        if os.path.exists(env_path):
            load_dotenv(env_path)

    parser = argparse.ArgumentParser(description="SerialBridge CLI for micro:bit gestures")
    parser.add_argument("--port", default=os.environ.get("SERIAL_PORT"), help="Serial port path")
    parser.add_argument("--baud", type=int, default=int(os.environ.get("BAUDRATE", 115200)))
    parser.add_argument("--cmd", choices=sorted(VALID_GESTURES), help="Gesture command to send")
    parser.add_argument("--retry", type=int, default=1, help="Retry connect attempts on failure")
    parser.add_argument("--timeout", type=float, default=0.5, help="Serial read/write timeout (s)")
    args = parser.parse_args(argv)

    if not args.port:
        parser.error("Missing --port (or set SERIAL_PORT in .env)")

    if not args.cmd:
        parser.error("Missing --cmd (choose from: %s)" % ", ".join(sorted(VALID_GESTURES)))

    return args


def main(argv: Optional[list[str]] = None) -> int:
    _setup_logging()
    args = parse_args(argv)

    bridge = SerialBridge(args.port, baudrate=args.baud, timeout_s=args.timeout)

    # Try to connect with limited retries to give better CLI UX
    attempts = 0
    while attempts <= max(0, int(args.retry)):
        try:
            bridge.connect()
            break
        except SerialException:
            attempts += 1
            if attempts > args.retry:
                logging.getLogger("SerialBridge").error(
                    "Unable to connect after %d attempts", attempts
                )
                return 2
            time.sleep(1.0)

    ok = bridge.send_command(args.cmd)
    bridge.close()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
