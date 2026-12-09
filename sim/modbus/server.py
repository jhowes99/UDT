"""Read-only Modbus TCP simulator for the sandbox. Serves DEMONSTRATION values only.

Registers come from a JSON file the studio writes (dcstudio-sim-modbus/1). The
top-level tables answer every unit id. A "units" entry gives one unit id its
own tables, the way a Modbus gateway fronts several devices on one IP.
Addresses in the file are wire addresses (zero based). Write function codes
are refused with exception 01.

Faults come from a second file (dcstudio-sim-modbus-faults/1), so a person or
the studio can make a unit misbehave on purpose:

  normal        answer as usual
  no-response   read the request and never answer it
  exception     answer with a Modbus exception (code 4, server device failure, unless set)
  delay         answer after delayMs milliseconds
  disconnect    close the connection

Both files are re-read when they change.
"""

from __future__ import annotations

import asyncio
import json
import os
import struct
from pathlib import Path

REGISTERS = Path(os.environ.get("SIM_REGISTERS", "/data/modbus-registers.json"))
FAULTS = Path(os.environ.get("SIM_FAULTS", "/data/modbus-faults.json"))
PORT = int(os.environ.get("SIM_PORT", "502"))
FORMAT = "dcstudio-sim-modbus/1"
FAULT_FORMAT = "dcstudio-sim-modbus-faults/1"
TABLES = ("coils", "discreteInputs", "holdingRegisters", "inputRegisters")
MODES = ("normal", "no-response", "exception", "delay", "disconnect")

_registers: dict = {"mtime": None, "map": {key: {} for key in TABLES}, "units": {}}
_faults: dict = {"mtime": None, "default": {"mode": "normal"}, "units": {}}


def _tables(data: dict) -> dict:
    return {key: {int(k): v for k, v in (data.get(key) or {}).items()} for key in TABLES}


def _mtime(path: Path) -> float | None:
    try:
        return path.stat().st_mtime
    except FileNotFoundError:
        return None


def table(unit: int = 0) -> dict:
    mtime = _mtime(REGISTERS)
    if mtime is not None and mtime != _registers["mtime"]:
        _registers["mtime"] = mtime
        try:
            data = json.loads(REGISTERS.read_text(encoding="utf-8"))
            if data.get("format") != FORMAT or data.get("demonstration") is not True:
                raise ValueError(f"not a {FORMAT} demonstration file")
            _registers["map"] = _tables(data)
            _registers["units"] = {int(u): _tables(t) for u, t in (data.get("units") or {}).items()}
            print(f"loaded {REGISTERS}: " + ", ".join(f"{k} {len(v)}" for k, v in _registers["map"].items()) + f", units {sorted(_registers['units'])}", flush=True)
        except (ValueError, TypeError, AttributeError) as exc:
            print(f"ignored {REGISTERS}: {exc}. Still serving the previous registers.", flush=True)
    return _registers["units"].get(unit, _registers["map"])


def fault(unit: int) -> dict:
    mtime = _mtime(FAULTS)
    if mtime is None:
        _faults.update({"mtime": None, "default": {"mode": "normal"}, "units": {}})
    elif mtime != _faults["mtime"]:
        _faults["mtime"] = mtime
        try:
            data = json.loads(FAULTS.read_text(encoding="utf-8"))
            if data.get("format") != FAULT_FORMAT:
                raise ValueError(f"not a {FAULT_FORMAT} file")
            default = data.get("default") or {"mode": "normal"}
            units = {int(u): f for u, f in (data.get("units") or {}).items()}
            for item in [default, *units.values()]:
                if item.get("mode") not in MODES:
                    raise ValueError(f"unknown mode {item.get('mode')!r}")
            _faults.update({"default": default, "units": units})
            print(f"faults: default {default['mode']}, " + ", ".join(f"unit {u} {f['mode']}" for u, f in sorted(units.items())), flush=True)
        except (ValueError, TypeError, AttributeError) as exc:
            print(f"ignored {FAULTS}: {exc}. Keeping the previous faults.", flush=True)
    return _faults["units"].get(unit, _faults["default"])


def bits(values: list[bool]) -> bytes:
    out = bytearray((len(values) + 7) // 8)
    for index, value in enumerate(values):
        if value:
            out[index // 8] |= 1 << (index % 8)
    return bytes(out)


def answer(function: int, body: bytes, unit: int = 0) -> bytes:
    if function not in (1, 2, 3, 4):
        return bytes([function | 0x80, 1])
    if len(body) < 4:
        return bytes([function | 0x80, 3])
    start, count = struct.unpack(">HH", body[:4])
    limit = 2000 if function in (1, 2) else 125
    if not 1 <= count <= limit:
        return bytes([function | 0x80, 3])
    data = table(unit)
    if function in (1, 2):
        source = data["coils" if function == 1 else "discreteInputs"]
        payload = bits([bool(source.get(start + i, False)) for i in range(count)])
    else:
        source = data["holdingRegisters" if function == 3 else "inputRegisters"]
        payload = b"".join(struct.pack(">H", int(source.get(start + i, 0)) & 0xFFFF) for i in range(count))
    return bytes([function, len(payload)]) + payload


async def reply(writer: asyncio.StreamWriter, transaction: int, protocol: int, unit: int, pdu: bytes, delay: float = 0) -> None:
    if delay:
        await asyncio.sleep(delay)
    if writer.is_closing():
        return
    body = answer(pdu[0], pdu[1:], unit)
    writer.write(struct.pack(">HHHB", transaction, protocol, len(body) + 1, unit) + body)
    await writer.drain()


async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    pending: set[asyncio.Task] = set()
    try:
        while True:
            header = await reader.readexactly(7)
            transaction, protocol, length, unit = struct.unpack(">HHHB", header)
            pdu = await reader.readexactly(length - 1)
            now = fault(unit)
            mode = now.get("mode", "normal")
            if mode == "disconnect":
                break
            if mode == "no-response":
                continue
            if mode == "exception":
                code = int(now.get("exception", 4))
                writer.write(struct.pack(">HHHB", transaction, protocol, 3, unit) + bytes([pdu[0] | 0x80, code]))
                await writer.drain()
                continue
            if mode == "delay":
                # Answer later without holding up the other units on this connection.
                task = asyncio.create_task(reply(writer, transaction, protocol, unit, pdu, int(now.get("delayMs", 5000)) / 1000))
                pending.add(task)
                task.add_done_callback(pending.discard)
                continue
            await reply(writer, transaction, protocol, unit, pdu)
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        for task in pending:
            task.cancel()
        writer.close()


async def main() -> None:
    table()
    fault(0)
    server = await asyncio.start_server(serve, "0.0.0.0", PORT)
    print(f"DEMONSTRATION Modbus simulator on port {PORT}, registers from {REGISTERS}, faults from {FAULTS}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
