import asyncio

from bleak import BleakClient, BleakScanner


async def find():
    return await BleakScanner.find_device_by_filter(
        lambda d, a: "micro:bit" in ((d.name or a.local_name) or ""), timeout=12.0
    )


async def main():
    dev = await find()
    if not dev:
        print("micro:bit not found.")
        return
    async with BleakClient(dev) as client:
        if not client.is_connected:
            print("connect failed")
            return
        for svc in client.services:
            print(f"SERVICE {svc.uuid}")
            for ch in svc.characteristics:
                props = ",".join(sorted(ch.properties))
                print(f"  CHAR {ch.uuid}  [{props}]")
                for d in ch.descriptors:
                    print(f"    DESC {d.uuid}")


asyncio.run(main())
