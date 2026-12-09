"""Read-only OPC UA server for the sandbox. Serves DEMONSTRATION values only.

It stands in for a third-party OPC UA server (an OEM's or a building
system's), so the studio can prove a UDT's {OPCServer} binding works with a
server other than Ignition's own. Nodes come from a JSON file the studio
writes (dcstudio-sim-opcua/1): string node ids in namespace 1, each with a
data type and a value. The file is re-read when it changes. Security is None
and login is anonymous, because only the sandbox can reach it. Writes are
refused: every variable is read-only.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from asyncua import Server, ua

NODES = Path(os.environ.get("SIM_NODES", "/data/opcua-nodes.json"))
ENDPOINT = os.environ.get("SIM_ENDPOINT", "opc.tcp://sim-opcua:4840")
FORMAT = "dcstudio-sim-opcua/1"
TYPES = {
    "Boolean": ua.VariantType.Boolean,
    "Int1": ua.VariantType.Int16,
    "Int2": ua.VariantType.Int16,
    "Int4": ua.VariantType.Int32,
    "Int8": ua.VariantType.Int64,
    "Float4": ua.VariantType.Float,
    "Float8": ua.VariantType.Double,
    "String": ua.VariantType.String,
}


def _value(kind: str, value):
    if kind == "Boolean":
        return bool(value)
    if kind.startswith("Float"):
        return float(value)
    if kind.startswith("Int"):
        return int(value)
    return str(value)


async def load(server: Server, folder, served: dict, seen: list) -> None:
    try:
        stamp = NODES.stat().st_mtime
    except FileNotFoundError:
        return
    if stamp == seen[0]:
        return
    seen[0] = stamp
    try:
        data = json.loads(NODES.read_text(encoding="utf-8"))
        if data.get("format") != FORMAT or data.get("demonstration") is not True:
            raise ValueError(f"not a {FORMAT} demonstration file")
        wanted = {item["id"]: (item["dataType"], _value(item["dataType"], item["value"])) for item in data.get("nodes", [])}
        unknown = sorted({kind for kind, _ in wanted.values()} - set(TYPES))
        if unknown:
            raise ValueError(f"unsupported data types {unknown}")
    except (ValueError, KeyError, TypeError) as exc:
        print(f"ignored {NODES}: {exc}. Still serving the previous nodes.", flush=True)
        return
    for node_id in list(served):
        kind, node = served[node_id]
        if node_id not in wanted or wanted[node_id][0] != kind:
            await server.delete_nodes([node])
            del served[node_id]
    for node_id, (kind, value) in wanted.items():
        variant = ua.Variant(value, TYPES[kind])
        if node_id in served:
            await served[node_id][1].write_value(ua.DataValue(variant))
            continue
        node = await folder.add_variable(ua.NodeId(node_id, 1), ua.QualifiedName(node_id, 1), variant)
        served[node_id] = (kind, node)
    print(f"loaded {NODES}: {len(wanted)} nodes", flush=True)


async def main() -> None:
    server = Server()
    await server.init()
    server.set_endpoint(ENDPOINT)
    server.set_server_name("dcstudio sandbox OPC UA simulator (DEMONSTRATION data)")
    server.set_security_policy([ua.SecurityPolicyType.NoSecurity])
    folder = await server.nodes.objects.add_folder(ua.NodeId("StudioVerify", 1), ua.QualifiedName("StudioVerify", 1))
    served: dict = {}
    seen = [None]
    async with server:
        print(f"DEMONSTRATION OPC UA simulator at {ENDPOINT}, nodes from {NODES}", flush=True)
        while True:
            await load(server, folder, served, seen)
            await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())
