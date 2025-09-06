import argparse
import asyncio

from bleak import BleakScanner


def parse_args():
    ap = argparse.ArgumentParser(description="Scan for BLE devices")
    ap.add_argument("--scan", type=float, default=15.0, help="Scan timeout seconds")
    ap.add_argument("--name", default=None, help="Filter by substring in name")
    return ap.parse_args()


async def main():
    args = parse_args()
    print(f"Scanning for {args.scan:.0f}s…")
    devs = await BleakScanner.discover(timeout=args.scan)
    if not devs:
        print("No BLE devices found.")
        return 1
    for d in devs:
        nm = d.name or ""
        if args.name and (args.name.lower() not in nm.lower()):
            continue
        print(f"{nm or '<no-name>'}  |  {d.address}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
