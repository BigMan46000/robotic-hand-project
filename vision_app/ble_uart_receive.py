import argparse
import asyncio
import os
import signal

from bleak import BleakClient, BleakScanner

from vision_app.ble_uart_utils import pick_uart_chars


def parse_args():
    ap = argparse.ArgumentParser(description="Subscribe to BLE UART notifications from micro:bit")
    ap.add_argument("--address", help="Exact BLE address/UUID to connect")
    ap.add_argument(
        "--name",
        default=os.environ.get("MICROBIT_NAME", "BBC micro:bit"),
        help="Device name substring to match if --address not given",
    )
    ap.add_argument("--scan", type=float, default=15.0, help="Scan timeout seconds")
    return ap.parse_args()


async def find_device(address: str | None, name_sub: str, timeout: float):
    if address:
        return address

    def match(d, _ad):
        nm = (d.name or "") + ""
        return name_sub.lower() in nm.lower()

    dev = await BleakScanner.find_device_by_filter(match, timeout=timeout)
    return dev.address if dev else None


async def main():
    args = parse_args()
    addr = await find_device(args.address, args.name, args.scan)
    if not addr:
        print("Device not found.")
        return 2

    stop = asyncio.Event()

    def _sigint(*_):
        stop.set()

    signal.signal(signal.SIGINT, _sigint)

    async with BleakClient(addr) as client:
        if not client.is_connected:
            print("Connect failed.")
            return 2
        _, rx_uuid = await pick_uart_chars(client)
        if not rx_uuid:
            print("No notify/indicate characteristic found.")
            return 2

        def _cb(_h, data: bytearray):
            try:
                print((data.decode(errors="ignore")).rstrip())
            except Exception:
                print(repr(data))

        await client.start_notify(rx_uuid, _cb)
        print("Subscribed. Ctrl-C to stop.")
        await stop.wait()
        await client.stop_notify(rx_uuid)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
