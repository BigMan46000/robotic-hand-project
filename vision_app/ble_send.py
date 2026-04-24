import asyncio, argparse
from bleak import BleakClient, BleakScanner

UART_SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
UUID_RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # write

async def find(name_substr: str):
    devs = await BleakScanner.discover()
    for d in devs:
        if name_substr.lower() in (d.name or "").lower():
            return d
    return None

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="BBC micro:bit")
    ap.add_argument("--cmd", default="open")
    args = ap.parse_args()

    dev = await find(args.name)
    if not dev:
        print("Device not found")
        return
    async with BleakClient(dev) as c:
        data = (args.cmd + "#").encode()
        await c.write_gatt_char(UUID_RX, data)
        print("Sent:", args.cmd)

if __name__ == "__main__":
    asyncio.run(main())
