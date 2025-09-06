import argparse
import asyncio
import os

from bleak import BleakClient, BleakScanner

from vision_app.ble_uart_utils import pick_uart_chars


def parse_args():
    ap = argparse.ArgumentParser(description="Send one BLE UART message to micro:bit")
    ap.add_argument("--address", help="Exact BLE address/UUID to connect")
    ap.add_argument(
        "--name",
        default=os.environ.get("MICROBIT_NAME", "BBC micro:bit"),
        help="Device name substring to match if --address not given",
    )
    ap.add_argument(
        "--msg", required=True, help="Message to send (include delimiter, e.g., 'open#')"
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
    async with BleakClient(addr) as client:
        if not client.is_connected:
            print("Connect failed.")
            return 2
        write_uuid, _ = await pick_uart_chars(client)
        if not write_uuid:
            print("UART write characteristic not found.")
            return 2
        await client.write_gatt_char(write_uuid, args.msg.encode(), response=True)
        print("OK sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
