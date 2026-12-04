"""Prove a Modbus UDT's addresses read Good, against the sandbox and a simulator.

Every address and value here is DEMONSTRATION data. The plan gives each
address parameter of a Modbus UDT a register the simulator serves, imports a
test device under _StudioVerify, and reads back quality and value.

The Gateway API cannot read tag values, so a sandbox-only clock tag runs a
value-changed script every two seconds that copies each member's quality and
value into a memory tag. The tag export returns that memory tag's value.
"""

from __future__ import annotations

import copy
import json
import struct
import time
from pathlib import Path
from typing import Any, Callable

from dcstudio.addresses import is_address
from dcstudio.bulk import VERIFY_FOLDER, _prefix_types
from dcstudio.gateway import GatewayError, SandboxGateway
from dcstudio.ignition import IgnitionNode, effective_node, export_node, filter_document, members_of, needed_types, parameter_keys

FORMAT = "dcstudio-sim-modbus/1"
DEVICE = "StudioVerifySim"
HOST = "sim-modbus"
FOLDER = "Sim"
STRING_CHARS = 16
NOTE = "DEMONSTRATION data from the sandbox simulator. It proves Ignition reads these addresses through the UDT. It says nothing about any real device's register map."


class SimError(ValueError):
    pass


def plan(types: dict[str, IgnitionNode], type_id: str) -> dict[str, Any]:
    """A demonstration register for each address parameter, plus the registers the simulator serves."""

    if type_id not in types:
        raise SimError(f"Unknown UDT {type_id!r}.")
    node = effective_node(types, type_id)
    params = parameter_keys(node)
    if "DeviceName" not in params:
        raise SimError(f"{type_id} has no DeviceName parameter, so it is not a device UDT.")
    registers: dict[str, dict[int, Any]] = {"coils": {}, "discreteInputs": {}, "holdingRegisters": {}, "inputRegisters": {}}
    points, skipped = [], []
    coil, register = 1, 1
    for index, member in enumerate(members_of(node)):
        path = member.opc_item_path or ""
        key = next((name for name in params if is_address(name) and name.startswith("Addr_") and "{" + name + "}" in path), None)
        if member.tag_type != "AtomicTag" or key is None:
            continue
        if not path.startswith("ns=1;s=[{DeviceName}]"):
            skipped.append({"member": member.path, "reason": "Not a Modbus address on the Ignition OPC UA server."})
            continue
        kind = member.data_type or "Int4"
        if kind == "Boolean":
            address, expected = f"C{coil}", index % 2 == 0
            registers["coils"][coil - 1] = expected
            coil += 1
        elif kind in ("Float4", "Float8"):
            expected = round(100 + index + 0.25, 2)
            words = struct.unpack(">HH", struct.pack(">f", expected)) if kind == "Float4" else struct.unpack(">HHHH", struct.pack(">d", expected))
            address = f"HR{'F' if kind == 'Float4' else 'D'}{register}"
            for offset, word in enumerate(words):
                registers["holdingRegisters"][register - 1 + offset] = word
            register += len(words)
        elif kind in ("Int4", "Int8"):
            expected = 1000 + index
            address = f"HRI{register}"
            for offset, word in enumerate(struct.unpack(">HH", struct.pack(">i", expected))):
                registers["holdingRegisters"][register - 1 + offset] = word
            register += 2
        elif kind in ("Int1", "Int2"):
            expected, address = index, f"HR{register}"
            registers["holdingRegisters"][register - 1] = index
            register += 1
        elif kind == "String":
            expected = f"DEMO{index}"
            raw = expected.encode("ascii").ljust(STRING_CHARS, b"\0")
            address = f"HRS{register}:{STRING_CHARS}"
            for offset in range(STRING_CHARS // 2):
                registers["holdingRegisters"][register - 1 + offset] = struct.unpack(">H", raw[offset * 2:offset * 2 + 2])[0]
            register += STRING_CHARS // 2
        else:
            skipped.append({"member": member.path, "reason": f"No demonstration encoding for {kind}."})
            continue
        points.append({"member": member.path, "parameter": key, "address": address, "dataType": kind, "expected": expected})
    if not points:
        raise SimError(f"{type_id} has no Modbus address parameters (Addr_...) to prove. The simulator speaks Modbus TCP only.")
    return {
        "type": type_id,
        "points": points,
        "skipped": skipped,
        "registers": {"format": FORMAT, "demonstration": True, "note": NOTE, **{k: {str(a): v for a, v in t.items()} for k, t in registers.items()}},
    }


def _report_script(paths: list[str], report: str) -> str:
    body = [
        "import json",
        "paths = " + json.dumps(paths),
        "values = system.tag.readBlocking(paths)",
        "out = {}",
        "for p, qv in zip(paths, values):",
        "\tout[p] = [str(qv.quality), unicode(qv.value)]",
        "system.tag.writeBlocking([" + json.dumps(report) + "], [json.dumps(out)])",
    ]
    return "\n".join("\t" + line for line in body)


def test_tags(the_plan: dict[str, Any], provider: str = "default", name: str = "Device") -> dict[str, Any]:
    root = f"[{provider}]{VERIFY_FOLDER}/{FOLDER}"
    parameters = {"DeviceName": DEVICE, **{point["parameter"]: point["address"] for point in the_plan["points"]}}
    paths = [f"{root}/{name}/{point['member']}" for point in the_plan["points"]]
    return {"tags": [{"name": VERIFY_FOLDER, "tagType": "Folder", "tags": [{"name": FOLDER, "tagType": "Folder", "tags": [
        {"name": name, "tagType": "UdtInstance", "typeId": f"{VERIFY_FOLDER}/{the_plan['type']}", "parameters": {k: {"dataType": "String", "value": v} for k, v in parameters.items()}},
        {"name": "Report", "tagType": "AtomicTag", "valueSource": "memory", "dataType": "String", "value": ""},
        {"name": "Clock", "tagType": "AtomicTag", "valueSource": "expr", "dataType": "DateTime", "expression": "now(2000)",
         "eventScripts": [{"eventid": "valueChanged", "script": _report_script(paths, f"{root}/Report")}]},
    ]}]}]}


def ensure_device(gateway: SandboxGateway, host: str = HOST) -> str:
    """Create the sandbox simulator device connection once. Never changes another device."""

    names = json.loads(gateway._request("GET", "/data/api/v1/resources/names/com.inductiveautomation.opcua/device"))
    existing = [item.get("name") if isinstance(item, dict) else item for item in names.get("items", [])]
    if DEVICE in existing:
        return "exists"
    described = json.loads(gateway._request("GET", "/data/api/v1/resources/type/com.inductiveautomation.opcua/device"))
    point = next((item for item in described.get("extensionPoints", []) if item.get("typeId") == "ModbusTcp"), None)
    if point is None:
        raise GatewayError("The sandbox has no Modbus TCP driver.")
    settings = _defaults(point["addComponent"]["settingsSchema"])
    settings.setdefault("connectivity", {}).update({"hostname": host, "port": 502})
    body = [{"name": DEVICE, "enabled": True, "description": "dcstudio sandbox simulator. DEMONSTRATION data only.",
             "config": {"profile": {"type": "ModbusTcp"}, "settings": settings}}]
    gateway._request("POST", "/data/api/v1/resources/com.inductiveautomation.opcua/device", body=json.dumps(body).encode("utf-8"), content_type="application/json")
    return "created"


def _defaults(schema: dict[str, Any]) -> Any:
    """The default settings a gateway form schema describes."""
    if schema.get("type") == "object":
        out = {}
        for key, child in (schema.get("properties") or {}).items():
            value = _defaults(child)
            if value is not None:
                out[key] = value
        return out
    return schema.get("default")


def _report_value(export: dict[str, Any]) -> dict[str, Any] | None:
    verify = next((n for n in export.get("tags", []) if n.get("name") == VERIFY_FOLDER), {})
    sim = next((n for n in verify.get("tags", []) if n.get("name") == FOLDER), {})
    report = next((n for n in sim.get("tags", []) if n.get("name") == "Report"), {})
    text = report.get("value")
    return json.loads(text) if isinstance(text, str) and text.startswith("{") else None


def _matches(point: dict[str, Any], quality: str, value: str) -> bool:
    if not quality.startswith("Good"):
        return False
    expected = point["expected"]
    if isinstance(expected, bool):
        return value.lower() == str(expected).lower()
    if isinstance(expected, (int, float)):
        try:
            return abs(float(value) - float(expected)) < 0.01
        except ValueError:
            return False
    return value.strip("\0 ") == expected


def prove(
    root: IgnitionNode,
    types: dict[str, IgnitionNode],
    type_id: str,
    gateway: SandboxGateway,
    registers_file: Path,
    provider: str = "default",
    timeout: float = 45,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    the_plan = plan(types, type_id)
    registers_file.parent.mkdir(parents=True, exist_ok=True)
    registers_file.write_text(json.dumps(the_plan["registers"], indent=1) + "\n", encoding="utf-8")
    try:
        if gateway.status() != "RUNNING":
            return {"status": "skipped", "summary": "The sandbox is not running.", "points": the_plan["points"]}
        trial_note = gateway.renew_trial()
        device = ensure_device(gateway)
        udts = _prefix_types(export_node(filter_document(root, set(needed_types(types, [type_id])))))
        first = gateway.import_tags(provider, json.dumps(udts).encode("utf-8"), "Overwrite")
        second = gateway.import_tags(provider, json.dumps(test_tags(the_plan, provider)).encode("utf-8"), "Overwrite")
        failures = (first.get("failures") or []) + (second.get("failures") or [])
        if failures:
            return {"status": "fail", "summary": f"The sandbox refused {len(failures)} tag node(s).", "details": failures[:20], "points": the_plan["points"]}
        member_paths = {f"[{provider}]{VERIFY_FOLDER}/{FOLDER}/Device/{p['member']}": p for p in the_plan["points"]}
        deadline = time.monotonic() + timeout
        report: dict[str, Any] | None = None
        while time.monotonic() < deadline:
            sleep(3)
            report = _report_value(gateway.export_tags(provider))
            if report and set(member_paths) <= set(report) and all(_matches(p, *report[path]) for path, p in member_paths.items()):
                break
    except GatewayError as exc:
        return {"status": "skipped", "summary": f"Could not use the sandbox: {exc}", "points": the_plan["points"]}
    rows = []
    for path, point in member_paths.items():
        quality, value = (report or {}).get(path, ["NoReport", ""])
        rows.append({**point, "quality": quality, "value": value, "ok": _matches(point, quality, value)})
    good = sum(row["ok"] for row in rows)
    return {
        "status": "pass" if good == len(rows) else "fail",
        "summary": f"{good} of {len(rows)} address(es) read Good with the expected DEMONSTRATION value through {type_id.split('/')[-1]}. Device {DEVICE} {device}.{trial_note}",
        "points": rows,
        "skipped": the_plan["skipped"],
        "note": NOTE,
    }
