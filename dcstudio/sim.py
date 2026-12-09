"""Prove a Modbus or BACnet UDT's addresses read Good, against the sandbox and a simulator.

Every address and value here is DEMONSTRATION data. The plan gives each
address parameter of a Modbus UDT a register, or each object parameter of a
BACnet UDT an object, that a simulator serves. It imports a test device under
_StudioVerify and reads back quality and value.

The Gateway API cannot read tag values, so a sandbox-only clock tag runs a
value-changed script every two seconds that copies each member's quality and
value into a memory tag. The tag export returns that memory tag's value.
"""

from __future__ import annotations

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
NOTE = "DEMONSTRATION data from the sandbox simulator. It proves Ignition reads these addresses through the UDT. It says nothing about any real device's register map or points list."

BACNET_FORMAT = "dcstudio-sim-bacnet/1"
BACNET_DEVICE = "StudioVerifyBacnet"
BACNET_LOCAL = "StudioVerifyLocal"
BACNET_HOST = "sim-bacnet"
BACNET_INSTANCE = 4194
BACNET_TYPE = "com.inductiveautomation.BacnetIpDeviceType"
LOCAL_DEVICE = "com.inductiveautomation.opcua.drivers.bacnet/BacnetIpLocalDeviceConfig"
DEVICES = "com.inductiveautomation.opcua/device"
# Ignition 8.3.6's BACnet driver does not expose characterstring-value objects
# (proven in the sandbox: Bad_NodeIdUnknown), so these text members read the
# device object's own properties. Item paths are as the driver browses them.
DEVICE_TEXT = {
    "Info/Manufacturer": ("Vendor_Name", "vendorName"),
    "Info/Model": ("Model_Name", "modelName"),
    "Info/Firmware": ("Firmware_Revision", "firmwareRevision"),
    "Info/SerialNumber": ("Serial_Number", "serialNumber"),
}


class SimError(ValueError):
    pass


def protocol(types: dict[str, IgnitionNode], type_id: str) -> str:
    """Modbus or BACnet: the simulator that can prove this UDT. Empty when neither can."""

    if type_id not in types:
        return ""
    node = effective_node(types, type_id)
    if "DeviceName" not in parameter_keys(node):
        return ""
    paths = [member.opc_item_path or "" for member in members_of(node)]
    for prefix, name in (("Addr_", "Modbus"), ("Obj_", "BACnet")):
        if any(path.startswith("ns=1;s=[{DeviceName}]{" + prefix) for path in paths):
            return name
    return ""


def _device_node(types: dict[str, IgnitionNode], type_id: str) -> tuple[IgnitionNode, list[str]]:
    if type_id not in types:
        raise SimError(f"Unknown UDT {type_id!r}.")
    node = effective_node(types, type_id)
    params = parameter_keys(node)
    if "DeviceName" not in params:
        raise SimError(f"{type_id} has no DeviceName parameter, so it is not a device UDT.")
    return node, params


def plan_for(types: dict[str, IgnitionNode], type_id: str) -> dict[str, Any]:
    """The plan for whichever simulator speaks this UDT's protocol."""

    return plan_bacnet(types, type_id) if protocol(types, type_id) == "BACnet" else plan(types, type_id)


def plan(types: dict[str, IgnitionNode], type_id: str, unit: int | None = None, variant: int = 0) -> dict[str, Any]:
    """A demonstration register for each Modbus address parameter, plus the registers the simulator serves.

    unit puts "<unit>." in front of every address, as a Modbus gateway with
    several devices behind it needs. variant shifts every value, so a second
    unit serves values the first does not.
    """

    node, params = _device_node(types, type_id)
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
            address, expected = f"C{coil}", (index + variant) % 2 == 0
            registers["coils"][coil - 1] = expected
            coil += 1
        elif kind in ("Float4", "Float8"):
            expected = round(100 + 500 * variant + index + 0.25, 2)
            words = struct.unpack(">HH", struct.pack(">f", expected)) if kind == "Float4" else struct.unpack(">HHHH", struct.pack(">d", expected))
            address = f"HR{'F' if kind == 'Float4' else 'D'}{register}"
            for offset, word in enumerate(words):
                registers["holdingRegisters"][register - 1 + offset] = word
            register += len(words)
        elif kind in ("Int4", "Int8"):
            expected = 1000 + 500 * variant + index
            address = f"HRI{register}"
            for offset, word in enumerate(struct.unpack(">HH", struct.pack(">i", expected))):
                registers["holdingRegisters"][register - 1 + offset] = word
            register += 2
        elif kind in ("Int1", "Int2"):
            expected, address = index + 100 * variant, f"HR{register}"
            registers["holdingRegisters"][register - 1] = expected
            register += 1
        elif kind == "String":
            expected = f"U{variant}DEMO{index}" if variant else f"DEMO{index}"
            raw = expected.encode("ascii").ljust(STRING_CHARS, b"\0")
            address = f"HRS{register}:{STRING_CHARS}"
            for offset in range(STRING_CHARS // 2):
                registers["holdingRegisters"][register - 1 + offset] = struct.unpack(">H", raw[offset * 2:offset * 2 + 2])[0]
            register += STRING_CHARS // 2
        else:
            skipped.append({"member": member.path, "reason": f"No demonstration encoding for {kind}."})
            continue
        points.append({"member": member.path, "parameter": key, "address": f"{unit}.{address}" if unit is not None else address, "dataType": kind, "expected": expected})
    if not points:
        raise SimError(f"{type_id} has no Modbus address parameters (Addr_...) or BACnet object parameters (Obj_...) to prove. The simulators speak Modbus TCP and BACnet/IP only.")
    return {
        "type": type_id,
        "protocol": "Modbus",
        "device": DEVICE,
        "points": points,
        "skipped": skipped,
        "registers": {"format": FORMAT, "demonstration": True, "note": NOTE, **{k: {str(a): v for a, v in t.items()} for k, t in registers.items()}},
    }


def plan_bacnet(types: dict[str, IgnitionNode], type_id: str) -> dict[str, Any]:
    """A demonstration BACnet object for each Obj_ parameter, plus the objects the simulator serves.

    Numbers become analog-value objects and booleans binary-value objects. The
    item paths use the form Ignition's BACnet driver shows when it browses the
    simulator, for example AnalogValue3.Present_Value.
    """

    node, params = _device_node(types, type_id)
    objects: list[dict[str, Any]] = []
    device: dict[str, str] = {}
    points, skipped = [], []
    counts = {"analog-value": 0, "binary-value": 0}
    for index, member in enumerate(members_of(node)):
        path = member.opc_item_path or ""
        key = next((name for name in params if name.startswith("Obj_") and "{" + name + "}" in path), None)
        if member.tag_type != "AtomicTag" or key is None:
            continue
        if not path.startswith("ns=1;s=[{DeviceName}]"):
            skipped.append({"member": member.path, "reason": "Not a BACnet item path on the Ignition OPC UA server."})
            continue
        kind = member.data_type or "Int4"
        if kind == "Boolean":
            counts["binary-value"] += 1
            expected = index % 2 == 0
            objects.append({"type": "binary-value", "instance": counts["binary-value"], "name": key, "value": expected})
            address = f"BinaryValue{counts['binary-value']}.Present_Value"
        elif kind in ("Float4", "Float8", "Int1", "Int2", "Int4", "Int8"):
            counts["analog-value"] += 1
            # Present_Value is a 32-bit REAL. These values are exact in it.
            expected = round(100 + index + 0.25, 2) if kind.startswith("Float") else 1000 + index
            objects.append({"type": "analog-value", "instance": counts["analog-value"], "name": key, "value": expected})
            address = f"AnalogValue{counts['analog-value']}.Present_Value"
        elif kind == "String" and member.path in DEVICE_TEXT:
            prop, attribute = DEVICE_TEXT[member.path]
            expected = f"DEMO{index}"
            device[attribute] = expected
            address = f"Device{BACNET_INSTANCE}.{prop}"
        elif kind == "String":
            skipped.append({"member": member.path, "reason": "Ignition's BACnet driver does not expose characterstring-value objects."})
            continue
        else:
            skipped.append({"member": member.path, "reason": f"No demonstration encoding for {kind}."})
            continue
        points.append({"member": member.path, "parameter": key, "address": address, "dataType": kind, "expected": expected})
    if not points:
        raise SimError(f"{type_id} has no BACnet object parameters (Obj_...) to prove.")
    return {
        "type": type_id,
        "protocol": "BACnet",
        "device": BACNET_DEVICE,
        "points": points,
        "skipped": skipped,
        "objects": {"format": BACNET_FORMAT, "demonstration": True, "note": NOTE, "deviceInstance": BACNET_INSTANCE, "device": device, "objects": objects},
    }


OPCUA_FORMAT = "dcstudio-sim-opcua/1"
OPCUA_CONNECTION = "StudioVerifyOpcUa"
OPCUA_ENDPOINT = "opc.tcp://sim-opcua:4840"
OPCUA_DEVICE = "OpcUaDevice"
OPC_CONNECTIONS = "ignition/opc-connection"


def plan_opcua(types: dict[str, IgnitionNode], type_id: str) -> dict[str, Any]:
    """The same demonstration points, served by a third-party OPC UA server instead of an Ignition driver.

    The test instance sets OPCServer to the sandbox's connection to that
    server, so the proof covers the {OPCServer} binding as well as the item
    paths. Each node id is exactly the item path the UDT builds:
    ns=1;s=[<DeviceName>]<address>.
    """

    base = plan_for(types, type_id)
    if "OPCServer" not in parameter_keys(effective_node(types, type_id)):
        raise SimError(f"{type_id} has no OPCServer parameter, so its OPC server cannot be changed per instance.")
    nodes = [{"id": f"[{OPCUA_DEVICE}]{point['address']}", "dataType": point["dataType"], "value": point["expected"]} for point in base["points"]]
    return {
        **{key: base[key] for key in ("type", "points", "skipped")},
        "protocol": "OPC UA",
        "device": OPCUA_DEVICE,
        "parameters": {"OPCServer": OPCUA_CONNECTION},
        "nodes": {"format": OPCUA_FORMAT, "demonstration": True, "note": NOTE, "nodes": nodes},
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


def test_tags(the_plan: dict[str, Any], provider: str = "default", name: str = "Device", more: list[tuple[str, dict[str, Any]]] = (), watch: list[str] = ()) -> dict[str, Any]:
    """The test instance (and any more instances), a report memory tag, and the clock whose script fills the report.

    watch adds members, such as CommOK, that the report reads on every instance without a demonstration value.
    """

    root = f"[{provider}]{VERIFY_FOLDER}/{FOLDER}"
    instances, paths = [], []
    for instance, a_plan in [(name, the_plan), *more]:
        parameters = {"DeviceName": a_plan.get("device", DEVICE), **a_plan.get("parameters", {}), **{point["parameter"]: point["address"] for point in a_plan["points"]}}
        instances.append({"name": instance, "tagType": "UdtInstance", "typeId": f"{VERIFY_FOLDER}/{a_plan['type']}", "parameters": {k: {"dataType": "String", "value": v} for k, v in parameters.items()}})
        paths += [f"{root}/{instance}/{point['member']}" for point in a_plan["points"]] + [f"{root}/{instance}/{member}" for member in watch]
    return {"tags": [{"name": VERIFY_FOLDER, "tagType": "Folder", "tags": [{"name": FOLDER, "tagType": "Folder", "tags": [
        *instances,
        {"name": "Report", "tagType": "AtomicTag", "valueSource": "memory", "dataType": "String", "value": ""},
        {"name": "Clock", "tagType": "AtomicTag", "valueSource": "expr", "dataType": "DateTime", "expression": "now(2000)",
         "eventScripts": [{"eventid": "valueChanged", "script": _report_script(paths, f"{root}/Report")}]},
    ]}]}]}


def _names(gateway: SandboxGateway, resource: str) -> list[str]:
    names = json.loads(gateway._request("GET", f"/data/api/v1/resources/names/{resource}"))
    return [item.get("name") if isinstance(item, dict) else item for item in names.get("items", [])]


def _create(gateway: SandboxGateway, resource: str, body: list[dict[str, Any]]) -> None:
    gateway._request("POST", f"/data/api/v1/resources/{resource}", body=json.dumps(body).encode("utf-8"), content_type="application/json")


def _driver_settings(gateway: SandboxGateway, type_id: str, label: str) -> dict[str, Any]:
    described = json.loads(gateway._request("GET", f"/data/api/v1/resources/type/{DEVICES}"))
    point = next((item for item in described.get("extensionPoints", []) if item.get("typeId") == type_id), None)
    if point is None:
        raise GatewayError(f"The sandbox has no {label} driver.")
    return _defaults(point["addComponent"]["settingsSchema"])


def ensure_device(gateway: SandboxGateway, host: str = HOST) -> str:
    """Create the sandbox Modbus simulator device connection once. Never changes another device."""

    if DEVICE in _names(gateway, DEVICES):
        return "exists"
    settings = _driver_settings(gateway, "ModbusTcp", "Modbus TCP")
    settings.setdefault("connectivity", {}).update({"hostname": host, "port": 502})
    _create(gateway, DEVICES, [{"name": DEVICE, "enabled": True, "description": "dcstudio sandbox simulator. DEMONSTRATION data only.",
                                "config": {"profile": {"type": "ModbusTcp"}, "settings": settings}}])
    return "created"


def ensure_bacnet_device(gateway: SandboxGateway, host: str = BACNET_HOST) -> str:
    """Create the sandbox BACnet local device and simulator device once. Never changes another device."""

    created = []
    if BACNET_LOCAL not in _names(gateway, LOCAL_DEVICE):
        config = json.loads(gateway._request("GET", f"/data/api/v1/resources/type/{LOCAL_DEVICE}"))["defaultConfig"]
        # The driver requires a broadcast address. The simulator is reached by unicast, so the limited broadcast does.
        config.setdefault("ipConnectivity", {})["broadcastAddress"] = "255.255.255.255"
        _create(gateway, LOCAL_DEVICE, [{"name": BACNET_LOCAL, "enabled": True, "description": "dcstudio sandbox simulator. DEMONSTRATION data only.", "config": config}])
        created.append("local device " + BACNET_LOCAL)
    if BACNET_DEVICE not in _names(gateway, DEVICES):
        settings = _driver_settings(gateway, BACNET_TYPE, "BACnet/IP")
        settings.setdefault("connectivity", {}).update({"localDevice": BACNET_LOCAL, "remoteAddress": host, "remoteDeviceNumber": BACNET_INSTANCE})
        # Poll, not COV. The simulator replaces its objects for each proof, and polling reads each one fresh.
        settings.setdefault("cov", {})["enabled"] = False
        _create(gateway, DEVICES, [{"name": BACNET_DEVICE, "enabled": True, "description": "dcstudio sandbox simulator. DEMONSTRATION data only.",
                                    "config": {"profile": {"type": BACNET_TYPE}, "settings": settings}}])
        created.append("device " + BACNET_DEVICE)
    return "created (" + ", ".join(created) + ")" if created else "exists"


def _client_security(gateway: SandboxGateway) -> dict[str, Any]:
    """The security section of the gateway's own loopback connection.

    Every OPC UA connection names the gateway's client keystore, even with no
    security. Its password is a secret the gateway sealed itself; the studio
    copies it unopened and never sees the plain text.
    """

    own = json.loads(gateway._request("GET", f"/data/api/v1/resources/find/{OPC_CONNECTIONS}/Ignition%20OPC%20UA%20Server"))
    security = ((own.get("config") or {}).get("settings") or {}).get("security")
    if not security:
        raise GatewayError("The sandbox's own OPC UA connection has no security settings to copy.")
    return security


def ensure_opcua_connection(gateway: SandboxGateway, endpoint: str = OPCUA_ENDPOINT) -> str:
    """Create the sandbox's OPC UA connection to the simulator once. Never changes another connection."""

    if OPCUA_CONNECTION in _names(gateway, OPC_CONNECTIONS):
        return "exists"
    settings = {
        "endpoint": {"discoveryUrl": endpoint, "endpointUrl": endpoint, "securityPolicy": "None", "securityMode": "None", "hostOverride": ""},
        "authentication": {"authenticationType": "ANONYMOUS"},
        # The gateway needs these sections even with no security. Values are the gateway's own defaults.
        "keepAlive": {"failuresAllowed": 1, "interval": 15000, "timeout": 10000},
        "advanced": {"connectTimeout": 5000, "acknowledgeTimeout": 5000, "requestTimeout": 60000, "sessionTimeout": 120000},
        "security": _client_security(gateway),
        "failover": {"enabled": False},
    }
    _create(gateway, OPC_CONNECTIONS, [{"name": OPCUA_CONNECTION, "enabled": True, "description": "dcstudio sandbox OPC UA simulator. DEMONSTRATION data only.",
                                        "config": {"profile": {"type": "com.inductiveautomation.OpcUaServerType"}, "settings": settings}}])
    return "created"


def restart_device(gateway: SandboxGateway, name: str, sleep: Callable[[float], None] = time.sleep) -> None:
    """Disable, then enable, one of the studio's simulator devices, so its driver reads the device again."""

    if name not in (DEVICE, BACNET_DEVICE):
        raise GatewayError(f"Refusing to restart {name!r}. The studio restarts only its own simulator devices.")
    for enabled in (False, True):
        current = json.loads(gateway._request("GET", f"/data/api/v1/resources/find/{DEVICES}/{name}"))
        body = {key: current[key] for key in ("name", "collection", "description", "signature", "config") if key in current}
        if name == BACNET_DEVICE:
            body["config"].setdefault("settings", {}).setdefault("cov", {})["enabled"] = False
        gateway._request("PUT", f"/data/api/v1/resources/{DEVICES}", body=json.dumps([{**body, "enabled": enabled}]).encode("utf-8"), content_type="application/json")
        sleep(2)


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


def write_sim_file(the_plan: dict[str, Any], sim_dir: Path) -> Path:
    """Write the file the plan's simulator serves from: work/sim/modbus-registers.json, bacnet-objects.json or opcua-nodes.json."""

    sim_dir.mkdir(parents=True, exist_ok=True)
    if the_plan["protocol"] == "OPC UA":
        path, data = sim_dir / "opcua-nodes.json", the_plan["nodes"]
    elif the_plan["protocol"] == "BACnet":
        path, data = sim_dir / "bacnet-objects.json", the_plan["objects"]
    else:
        path, data = sim_dir / "modbus-registers.json", the_plan["registers"]
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return path


def prove(
    root: IgnitionNode,
    types: dict[str, IgnitionNode],
    type_id: str,
    gateway: SandboxGateway,
    sim_dir: Path,
    provider: str = "default",
    timeout: float = 45,
    sleep: Callable[[float], None] = time.sleep,
    via: str = "",
) -> dict[str, Any]:
    """Prove the UDT against the simulator that speaks its protocol. sim_dir is work/sim.

    via="opcua" serves the same points from the OPC UA simulator instead, through the sandbox's connection to it.
    """

    the_plan = plan_opcua(types, type_id) if via == "opcua" else plan_for(types, type_id)
    write_sim_file(the_plan, sim_dir)
    member_paths = {f"[{provider}]{VERIFY_FOLDER}/{FOLDER}/Device/{p['member']}": p for p in the_plan["points"]}
    try:
        if gateway.status() != "RUNNING":
            return {"status": "skipped", "summary": "The sandbox is not running.", "points": the_plan["points"]}
        trial_note = gateway.renew_trial()
        if the_plan["protocol"] == "OPC UA":
            device = ensure_opcua_connection(gateway)
            sleep(2)  # the simulator rereads its file every second
        elif the_plan["protocol"] == "BACnet":
            device = ensure_bacnet_device(gateway)
            # The simulator rereads its file every 2 seconds. The driver learns new objects only when the device restarts.
            sleep(3)
            restart_device(gateway, BACNET_DEVICE, sleep)
        else:
            device = ensure_device(gateway)
        udts = _prefix_types(export_node(filter_document(root, set(needed_types(types, [type_id])))))
        first = gateway.import_tags(provider, json.dumps(udts).encode("utf-8"), "Overwrite")
        second = gateway.import_tags(provider, json.dumps(test_tags(the_plan, provider)).encode("utf-8"), "Overwrite")
        failures = (first.get("failures") or []) + (second.get("failures") or [])
        if failures:
            return {"status": "fail", "summary": f"The sandbox refused {len(failures)} tag node(s).", "details": failures[:20], "points": the_plan["points"]}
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
        "protocol": the_plan["protocol"],
        "summary": f"{good} of {len(rows)} address(es) read Good with the expected DEMONSTRATION value through {type_id.split('/')[-1]} ({the_plan['protocol']} simulator). {'Connection ' + OPCUA_CONNECTION if the_plan['protocol'] == 'OPC UA' else 'Device ' + the_plan['device']} {device}.{trial_note}",
        "points": rows,
        "skipped": the_plan["skipped"],
        "note": NOTE,
    }


# Fault checks: make the Modbus simulator misbehave on purpose and check that the UDT notices.

FAULT_FORMAT = "dcstudio-sim-modbus-faults/1"
FAULT_MODES = ("normal", "no-response", "exception", "delay", "disconnect")
FAULT_UNIT = 2
TABLES = ("coils", "discreteInputs", "holdingRegisters", "inputRegisters")
# name, mode for every unit, mode for unit 2, what Device (unit 0) should do, what Device2 (unit 2) should do, what it shows
SCENARIOS = [
    ("Normal", "normal", "normal", "good", "good",
     "Both units answer. Every member reads Good with its demonstration value."),
    ("Unit 2 answers with exception 04", "normal", "exception", "good", "bad",
     "Unit 2 answers every read with Modbus exception 04, server device failure. Its members go Bad and its CommOK goes false. Unit 0 on the same connection stays Good."),
    ("Unit 2 stops answering", "normal", "no-response", "any", "bad",
     "Unit 2 never answers. Its members go Bad and its CommOK goes false. Unit 0 shares the connection, so the driver's timeouts and reconnects can disturb it too. This check does not judge unit 0."),
    ("Every answer is 5 s late", "delay", "delay", "bad", "bad",
     "Answers arrive after 5 seconds, longer than the driver's 2 second timeout. Every member goes Bad and CommOK goes false."),
    ("Connection dropped", "disconnect", "disconnect", "bad", "bad",
     "The simulator closes every connection. Every member goes Bad and CommOK goes false."),
]
# After each fault the simulator goes back to normal, and every member must read Good again before the next one starts.


def write_faults(sim_dir: Path, default: str = "normal", units: dict[int, str] | None = None, exception: int = 4, delay_ms: int = 5000) -> dict[str, Any]:
    """Write work/sim/modbus-faults.json. The simulator applies it within a request or two."""

    if not 1 <= int(exception) <= 255:
        raise SimError("A Modbus exception code is 1 to 255.")

    def entry(mode: str) -> dict[str, Any]:
        if mode not in FAULT_MODES:
            raise SimError(f"Unknown fault {mode!r}. Use one of: {', '.join(FAULT_MODES)}.")
        extra = {"exception": int(exception)} if mode == "exception" else {"delayMs": int(delay_ms)} if mode == "delay" else {}
        return {"mode": mode, **extra}

    data = {"format": FAULT_FORMAT, "demonstration": True, "default": entry(default), "units": {str(int(unit)): entry(mode) for unit, mode in (units or {}).items()}}
    sim_dir.mkdir(parents=True, exist_ok=True)
    (sim_dir / "modbus-faults.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def read_faults(sim_dir: Path) -> dict[str, Any]:
    path = sim_dir / "modbus-faults.json"
    if not path.exists():
        return {"format": FAULT_FORMAT, "demonstration": True, "default": {"mode": "normal"}, "units": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _state(points: list[dict[str, Any]], report: dict[str, Any], base: str, watch: list[str]) -> dict[str, Any]:
    rows = [(point, *report.get(f"{base}/{point['member']}", ["NoReport", ""])) for point in points]
    good = sum(_matches(point, quality, value) for point, quality, value in rows)
    bad = sum(not quality.startswith("Good") for _, quality, _ in rows)
    qualities = sorted({quality.split("(")[0] for _, quality, _ in rows if not quality.startswith("Good")})
    comm = report.get(f"{base}/CommOK", ["", ""])[1].lower() if "CommOK" in watch else None
    return {"points": len(rows), "good": good, "bad": bad, "commOK": comm, "badQualities": qualities}


def _meets(state: dict[str, Any], want: str) -> bool:
    if want == "any":
        return True
    if want == "good":
        return state["good"] == state["points"] and state["commOK"] in (None, "true")
    return state["bad"] == state["points"] and state["commOK"] in (None, "false")


def _describe(state: dict[str, Any]) -> str:
    text = f"{state['good']} of {state['points']} Good"
    if state["bad"]:
        text += f", {state['bad']} Bad ({', '.join(state['badQualities'])})"
    if state["commOK"] is not None:
        text += f", CommOK {state['commOK'] or 'unread'}"
    return text


def prove_faults(
    root: IgnitionNode,
    types: dict[str, IgnitionNode],
    type_id: str,
    gateway: SandboxGateway,
    sim_dir: Path,
    provider: str = "default",
    timeout: float = 40,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Run each fault scenario against two instances of a Modbus UDT, on unit 0 and unit 2, and check each one is noticed.

    The simulator is always set back to normal at the end, pass or fail.
    """

    if protocol(types, type_id) != "Modbus":
        raise SimError("Fault checks use the Modbus simulator. Pick a _Modbus UDT, for example UPS_Modbus.")
    one = plan(types, type_id)
    two = plan(types, type_id, unit=FAULT_UNIT, variant=1)
    registers = {**one["registers"], "units": {str(FAULT_UNIT): {key: two["registers"][key] for key in TABLES}}}
    node = effective_node(types, type_id)
    watch = ["CommOK"] if any(member.path == "CommOK" for member in members_of(node)) else []
    base = f"[{provider}]{VERIFY_FOLDER}/{FOLDER}"
    results: list[dict[str, Any]] = []
    try:
        write_faults(sim_dir)
        (sim_dir / "modbus-registers.json").write_text(json.dumps(registers, indent=1) + "\n", encoding="utf-8")
        if gateway.status() != "RUNNING":
            return {"status": "skipped", "summary": "The sandbox is not running.", "scenarios": []}
        trial_note = gateway.renew_trial()
        device = ensure_device(gateway)
        udts = _prefix_types(export_node(filter_document(root, set(needed_types(types, [type_id])))))
        first = gateway.import_tags(provider, json.dumps(udts).encode("utf-8"), "Overwrite")
        second = gateway.import_tags(provider, json.dumps(test_tags(one, provider, more=[("Device2", two)], watch=watch)).encode("utf-8"), "Overwrite")
        failures = (first.get("failures") or []) + (second.get("failures") or [])
        if failures:
            return {"status": "fail", "summary": f"The sandbox refused {len(failures)} tag node(s).", "details": failures[:20], "scenarios": []}
        def wait(want_one: str, want_two: str) -> tuple[bool, int, dict[str, Any]]:
            started = time.monotonic()
            states: dict[str, Any] = {}
            while time.monotonic() < started + timeout:
                sleep(3)
                report = _report_value(gateway.export_tags(provider)) or {}
                states = {"Device": _state(one["points"], report, f"{base}/Device", watch), "Device2": _state(two["points"], report, f"{base}/Device2", watch)}
                if _meets(states["Device"], want_one) and _meets(states["Device2"], want_two):
                    return True, round(time.monotonic() - started), states
            return False, round(time.monotonic() - started), states

        for name, default, unit_mode, want_one, want_two, meaning in SCENARIOS:
            write_faults(sim_dir, default, {FAULT_UNIT: unit_mode})
            ok, seconds, states = wait(want_one, want_two)
            row = {
                "scenario": name, "meaning": meaning, "ok": ok, "seconds": seconds,
                "unit0": {"expected": want_one, "observed": _describe(states["Device"]) if states else "no report"},
                "unit2": {"expected": want_two, "observed": _describe(states["Device2"]) if states else "no report"},
            }
            if default != "normal" or unit_mode != "normal":
                write_faults(sim_dir)
                recovered, back, after = wait("good", "good")
                row.update({"recovered": recovered, "recoverySeconds": back,
                            "recoveredState": {"unit0": _describe(after["Device"]), "unit2": _describe(after["Device2"])} if after else "no report"})
                row["ok"] = ok and recovered
            results.append(row)
    except GatewayError as exc:
        return {"status": "skipped", "summary": f"Could not use the sandbox: {exc}", "scenarios": results}
    finally:
        write_faults(sim_dir)
    passed = sum(row["ok"] for row in results)
    return {
        "status": "pass" if passed == len(SCENARIOS) else "fail",
        "summary": f"{passed} of {len(SCENARIOS)} fault scenario(s) behaved as expected, and recovered, for {type_id.split('/')[-1]} on unit 0 and unit {FAULT_UNIT}. Device {DEVICE} {device}.{trial_note} The simulator is back to normal.",
        "scenarios": results,
        "watch": watch,
        "note": NOTE,
    }
