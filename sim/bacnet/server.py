"""Read-only BACnet/IP simulator for the sandbox. Serves DEMONSTRATION values only.

Objects come from a JSON file the studio writes (dcstudio-sim-bacnet/1). The
file is re-read when it changes, and the object list is replaced. Numbers are
analog-value objects and booleans binary-value objects. Text goes into the
device object's own properties (vendor name, model name, firmware revision,
serial number), because Ignition's BACnet driver does not show
characterstring-value objects. WriteProperty is refused.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
from pathlib import Path

from bacpypes3.app import Application
from bacpypes3.argparse import SimpleArgumentParser
from bacpypes3.errors import ExecutionError
from bacpypes3.local.analog import AnalogValueObject
from bacpypes3.local.binary import BinaryValueObject

OBJECTS = Path(os.environ.get("SIM_OBJECTS", "/data/bacnet-objects.json"))
FORMAT = "dcstudio-sim-bacnet/1"
DEVICE_INSTANCE = int(os.environ.get("SIM_DEVICE", "4194"))
DEVICE_TEXT = ("vendorName", "modelName", "firmwareRevision", "serialNumber")


def make(item: dict):
    common = {"objectName": item["name"], "statusFlags": [0, 0, 0, 0], "eventState": "normal", "outOfService": False}
    if item["type"] == "analog-value":
        return AnalogValueObject(objectIdentifier=("analog-value", item["instance"]), presentValue=float(item["value"]), units="noUnits", **common)
    if item["type"] == "binary-value":
        return BinaryValueObject(objectIdentifier=("binary-value", item["instance"]), presentValue="active" if item["value"] else "inactive", **common)
    raise ValueError(f"Unsupported object type {item['type']!r}.")


class ReadOnlyApplication(Application):
    async def do_WritePropertyRequest(self, apdu) -> None:
        raise ExecutionError(errorClass="property", errorCode="writeAccessDenied")

    async def do_WritePropertyMultipleRequest(self, apdu) -> None:
        raise ExecutionError(errorClass="property", errorCode="writeAccessDenied")


def load(app: Application, seen: list) -> None:
    try:
        stamp = OBJECTS.stat().st_mtime
    except FileNotFoundError:
        return
    if stamp == seen[0]:
        return
    seen[0] = stamp
    try:
        data = json.loads(OBJECTS.read_text(encoding="utf-8"))
        if data.get("format") != FORMAT or data.get("demonstration") is not True:
            raise ValueError(f"not a {FORMAT} demonstration file")
        new = [make(item) for item in data.get("objects", [])]
    except (ValueError, KeyError, TypeError) as exc:
        print(f"ignored {OBJECTS}: {exc}. Still serving the previous objects.", flush=True)
        return
    for obj in [o for o in app.objectIdentifier.values() if isinstance(o, (AnalogValueObject, BinaryValueObject))]:
        app.delete_object(obj)
    for obj in new:
        app.add_object(obj)
    device = data.get("device") or {}
    for attribute in DEVICE_TEXT:
        setattr(app.device_object, attribute, str(device.get(attribute, "DEMONSTRATION")))
    # Clients cache the object list until Database_Revision changes, as BACnet intends.
    app.device_object.databaseRevision = int(stamp) & 0x7FFFFFFF
    print(f"loaded {OBJECTS}: {len(data.get('objects', []))} objects", flush=True)


async def main() -> None:
    address = socket.gethostbyname(socket.gethostname())
    args = SimpleArgumentParser().parse_args(["--name", "StudioVerifyBacnet", "--instance", str(DEVICE_INSTANCE), "--address", f"{address}/16"])
    app = ReadOnlyApplication.from_args(args)
    print(f"DEMONSTRATION BACnet/IP simulator at {address}:47808, device {DEVICE_INSTANCE}, objects from {OBJECTS}", flush=True)
    seen = [None]
    while True:
        load(app, seen)
        await asyncio.sleep(2)


if __name__ == "__main__":
    asyncio.run(main())
