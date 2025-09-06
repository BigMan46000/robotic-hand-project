from __future__ import annotations

import os
from typing import Optional, Tuple

from bleak import BleakClient

# Nordic UART Service UUIDs (micro:bit Bluetooth UART)
NUS_SERVICE = os.environ.get("NUS_SERVICE", "6e400001-b5a3-f393-e0a9-e50e24dcca9e")
NUS_TX_CHAR = os.environ.get("NUS_TX_CHAR", "6e400002-b5a3-f393-e0a9-e50e24dcca9e")  # WRITE
NUS_RX_CHAR = os.environ.get("NUS_RX_CHAR", "6e400003-b5a3-f393-e0a9-e50e24dcca9e")  # NOTIFY


async def pick_uart_chars(client: BleakClient) -> Tuple[Optional[str], Optional[str]]:
    """
    Return (write_uuid, notify_uuid) for the attached NUS service.
    Compatible with multiple Bleak versions without type: ignore.
    """
    # Populate services cache if method exists (varies by bleak version)
    get_services = getattr(client, "get_services", None)
    if get_services is not None:
        await get_services()  # runtime method on some versions

    services = getattr(client, "services", None)
    write_uuid: Optional[str] = None
    notify_uuid: Optional[str] = None

    if services is not None:
        svc = services.get_service(NUS_SERVICE)
        if svc:
            for ch in svc.characteristics:
                props = set(ch.properties or [])
                if "write" in props or "write-without-response" in props:
                    write_uuid = ch.uuid
                if "notify" in props or "indicate" in props:
                    notify_uuid = ch.uuid

        # Fallback: scan all services for properties if either is missing
        if not (write_uuid and notify_uuid):
            for svc2 in services:
                for ch in svc2.characteristics:
                    props = set(ch.properties or [])
                    if not write_uuid and ("write" in props or "write-without-response" in props):
                        write_uuid = ch.uuid
                    if not notify_uuid and ("notify" in props or "indicate" in props):
                        notify_uuid = ch.uuid

    return write_uuid, notify_uuid
