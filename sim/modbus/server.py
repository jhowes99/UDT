"""Read-only Modbus TCP simulator for the sandbox. Serves DEMONSTRATION values only.

Registers come from a JSON file the studio writes (dcstudio-sim-modbus/1). The
file is re-read when it changes. Addresses in the file are wire addresses
(zero based). Write function codes are refused with exception 01.
"""

from __future__ import annotations

import asyncio
import json
import os
import struct
from pathlib import Path

REGISTERS = Path(os.environ.get("SIM_REGISTERS", "/data/modbus-registers.json"))
PORT = int(os.environ.get("SIM_PORT", "502"))
FORMAT = "dcstudio-sim-modbus/1"

_cache: dict = {"mtime": None, "map": {"coils": {}, "discreteInputs": {}, "holdingRegisters": {}, "inputRegisters": {}}}


def table() -> dict:
    try:
        mtime = REGISTERS.stat().st_mtime
    except FileNotFoundError:
        return _cache["map"]
    if mtime != _cache["mtime"]:
        data = json.loads(REGISTERS.read_text(encoding="utf-8"))
        if data.get("format") != FORMAT or data.get("demonstration") is not True:
            raise SystemExit(f"{REGISTERS} is not a {FORMAT} demonstration file.")
        _cache["map"] = {key: {int(k): v for k, v in (data.get(key) or {}).items()} for key in ("coils", "discreteInputs", "holdingRegisters", "inputRegisters")}
        _cache["mtime"] = mtime
        print(f"loaded {REGISTERS}: " + ", ".join(f"{k} {len(v)}" for k, v in _cache["map"].items()), flush=True)
    return _cache["map"]


def bits(values: list[bool]) -> bytes:
    out = bytearray((len(values) + 7) // 8)
    for index, value in enumerate(values):
        if value:
            out[index // 8] |= 1 << (index % 8)
    return bytes(out)


def answer(function: int, body: bytes) -> bytes:
    if function not in (1, 2, 3, 4):
        return bytes([function | 0x80, 1])
    if len(body) < 4:
        return bytes([function | 0x80, 3])
    start, count = struct.unpack(">HH", body[:4])
    limit = 2000 if function in (1, 2) else 125
    if not 1 <= count <= limit:
        return bytes([function | 0x80, 3])
    data = table()
    if function in (1, 2):
        source = data["coils" if function == 1 else "discreteInputs"]
        payload = bits([bool(source.get(start + i, False)) for i in range(count)])
    else:
        source = data["holdingRegisters" if function == 3 else "inputRegisters"]
        payload = b"".join(struct.pack(">H", int(source.get(start + i, 0)) & 0xFFFF) for i in range(count))
    return bytes([function, len(payload)]) + payload


async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while True:
            header = await reader.readexactly(7)
            transaction, protocol, length, unit = struct.unpack(">HHHB", header)
            pdu = await reader.readexactly(length - 1)
            reply = answer(pdu[0], pdu[1:])
            writer.write(struct.pack(">HHHB", transaction, protocol, len(reply) + 1, unit) + reply)
            await writer.drain()
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()


async def main() -> None:
    table()
    server = await asyncio.start_server(serve, "0.0.0.0", PORT)
    print(f"DEMONSTRATION Modbus simulator on port {PORT}, registers from {REGISTERS}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
