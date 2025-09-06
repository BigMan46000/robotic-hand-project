import argparse
import asyncio
import contextlib
import os

from bleak import BleakClient, BleakScanner

from vision_app.ble_uart_utils import pick_uart_chars


def parse_args():
    ap = argparse.ArgumentParser(description="Interactive BLE UART console for micro:bit")
    ap.add_argument("--address", help="Exact BLE address/UUID to connect")
    ap.add_argument(
        "--name",
        default=os.environ.get("MICROBIT_NAME", "BBC micro:bit"),
        help="Device name substring to match if --address not given",
    )
    ap.add_argument("--eol", default="#", help="Line ending appended to each send (default '#')")
    ap.add_argument("--scan", type=float, default=15.0, help="Scan timeout seconds")
    return ap.parse_args()


async def find_device(address: str | None, name_sub: str, timeout: float):
    if address:
        print(f"Connecting to address: {address}")
        return address

    print(f"Scanning up to {timeout:.0f}s for name containing: {name_sub!r}…")

    def match(d, _ad):
        nm = (d.name or "") + ""
        return name_sub.lower() in nm.lower()

    dev = await BleakScanner.find_device_by_filter(match, timeout=timeout)
    if not dev:
        print("Device not found.")
        return None
    print(f"Found: {dev.name or '<no-name>'}  |  {dev.address}")
    return dev.address


async def console_loop(client: BleakClient, write_uuid: str, rx_uuid: str, eol: str):
    print("Connected. Type messages. Ctrl-C to quit.")

    # Subscribe to notifications, if available
    def _cb(_h, data: bytearray):
        try:
            print(f"\n[notify] {data.decode(errors='ignore').rstrip()}")
        except Exception:
            print(f"\n[notify bytes] {data!r}")

    try:
        await client.start_notify(rx_uuid, _cb)
    except Exception:
        print("(notify subscription failed — continuing without RX)")

    while True:
        try:
            line = await asyncio.to_thread(input, "> ")
        except (EOFError, KeyboardInterrupt):
            break

        msg = (line or "").strip()
        if not msg:
            continue

        payload = (msg + eol).encode()
        try:
            await client.write_gatt_char(write_uuid, payload, response=True)
        except Exception as e:
            print(f"(write failed: {e})")
            break

    with contextlib.suppress(Exception):
        await client.stop_notify(rx_uuid)


async def main():
    args = parse_args()
    addr = await find_device(args.address, args.name, args.scan)
    if not addr:
        return 2

    async with BleakClient(addr) as client:
        if not client.is_connected:
            print("Connect failed.")
            return 2

        write_uuid, rx_uuid = await pick_uart_chars(client)
        if not write_uuid:
            print("Could not find a writable UART characteristic. Reflash MakeCode with UART.")
            return 2
        if not rx_uuid:
            print("(No notify characteristic detected — proceeding TX-only)")
            rx_uuid = write_uuid  # dummy

        await console_loop(client, write_uuid, rx_uuid, args.eol)

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
