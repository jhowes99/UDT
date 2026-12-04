"""Write the data center UDT library to library/udts.

    python tools/build_udt_library.py

Each equipment class gets a protocol-neutral base type and protocol children
(Modbus, BACnet, SNMP, MQTT Sparkplug) that inherit from it. Point lists are a
generic DCIM/EPMS set, not taken from any manufacturer. Device addresses are
UDT parameters left empty, to be filled from the OEM's own register map or
MIB. The one exception is UPS_SNMP_RFC1628: its OIDs come from the IETF
UPS-MIB, RFC 1628, a public standard.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dcstudio.ignition import bind_parameters  # noqa: E402

OUT = ROOT / "library" / "udts"
BASE = "DataCenter"
OPC_SERVER = "Ignition OPC UA Server"

# (path, dataType, engUnit). An optional fourth item is an expression for a
# calculated member. Calculated members stay calculated in every child.
COMMON = [
    ("CommOK", "Boolean", ""),
    ("AlarmSummary", "Boolean", ""),
    ("Info/Manufacturer", "String", ""),
    ("Info/Model", "String", ""),
    ("Info/SerialNumber", "String", ""),
    ("Info/Firmware", "String", ""),
]


def phases(prefix: str, unit: str, kind: str = "Float4", names: tuple[str, ...] = ("L1", "L2", "L3")) -> list[tuple]:
    return [(f"{prefix}{name}", kind, unit) for name in names]


CLASSES: dict[str, dict] = {
    "Electrical/UPS/UPS": {
        "label": "UPS",
        "points": [
            *phases("Input/Voltage", "V"), ("Input/Frequency", "Float4", "Hz"), *phases("Input/Current", "A"),
            *phases("Output/Voltage", "V"), *phases("Output/Current", "A"), ("Output/Frequency", "Float4", "Hz"),
            ("Output/PowerKW", "Float4", "kW"), ("Output/ApparentPowerKVA", "Float4", "kVA"), ("Output/LoadPercent", "Float4", "%"),
            ("Battery/Voltage", "Float4", "V"), ("Battery/Current", "Float4", "A"), ("Battery/ChargePercent", "Float4", "%"),
            ("Battery/RuntimeMinutes", "Float4", "min"), ("Battery/Temperature", "Float4", "°C"), ("Battery/SecondsOnBattery", "Int4", "s"),
            ("Status/OnBattery", "Boolean", ""), ("Status/OnBypass", "Boolean", ""), ("Status/BatteryLow", "Boolean", ""),
            ("Status/ReplaceBattery", "Boolean", ""), ("Status/AlarmCount", "Int4", ""),
        ],
        "protocols": ["Modbus", "SNMP", "MQTT"],
    },
    "Electrical/PDU/PDU": {
        "label": "rack or floor PDU",
        "points": [
            *phases("Input/Voltage", "V"), *phases("Input/Current", "A"), ("Input/Frequency", "Float4", "Hz"),
            ("Power/ActiveKW", "Float4", "kW"), ("Power/ApparentKVA", "Float4", "kVA"), ("Power/PowerFactor", "Float4", ""),
            ("Power/EnergyKWh", "Float8", "kWh"), ("Status/OverloadAlarm", "Boolean", ""), ("Status/BreakerTripped", "Boolean", ""),
        ],
        "protocols": ["Modbus", "SNMP", "MQTT"],
    },
    "Electrical/RPP/RPP": {
        "label": "remote power panel",
        "points": [
            *phases("Main/Voltage", "V"), *phases("Main/Current", "A"), ("Main/NeutralCurrent", "Float4", "A"),
            ("Main/ActiveKW", "Float4", "kW"), ("Main/EnergyKWh", "Float8", "kWh"), ("Main/BreakerClosed", "Boolean", ""),
            ("Status/BranchAlarm", "Boolean", ""), ("Status/GroundFault", "Boolean", ""),
        ],
        "protocols": ["Modbus", "MQTT"],
    },
    "Electrical/Meter/PowerMeter": {
        "label": "power meter",
        "points": [
            *phases("Voltage/LN_", "V", names=("L1", "L2", "L3")), *phases("Voltage/LL_", "V", names=("L1L2", "L2L3", "L3L1")),
            *phases("Current/", "A"), ("Current/Neutral", "Float4", "A"), ("Power/ActiveKW", "Float4", "kW"),
            ("Power/ReactiveKVAR", "Float4", "kVAR"), ("Power/ApparentKVA", "Float4", "kVA"), ("Power/PowerFactor", "Float4", ""),
            ("Power/Frequency", "Float4", "Hz"), ("Energy/ActiveKWh", "Float8", "kWh"), ("Energy/ReactiveKVARh", "Float8", "kVARh"),
            ("Quality/THDVoltage", "Float4", "%"), ("Quality/THDCurrent", "Float4", "%"),
        ],
        "protocols": ["Modbus", "BACnet", "MQTT"],
    },
    "Electrical/Switchgear/Breaker": {
        "label": "switchgear breaker",
        "points": [
            ("Status/Closed", "Boolean", ""), ("Status/Tripped", "Boolean", ""), ("Status/RackedIn", "Boolean", ""),
            ("Status/Remote", "Boolean", ""), ("Status/SpringCharged", "Boolean", ""), *phases("Current/", "A"),
            ("Power/ActiveKW", "Float4", "kW"), ("Trip/LastCause", "String", ""), ("Trip/Count", "Int4", ""),
        ],
        "protocols": ["Modbus", "MQTT"],
    },
    "Electrical/Transfer/ATS": {
        "label": "automatic transfer switch",
        "points": [
            ("Source1/Available", "Boolean", ""), ("Source2/Available", "Boolean", ""), ("Status/OnSource1", "Boolean", ""),
            ("Status/OnSource2", "Boolean", ""), ("Status/InTest", "Boolean", ""), ("Status/TransferInhibit", "Boolean", ""),
            *phases("Source1/Voltage", "V"), *phases("Source2/Voltage", "V"), ("Load/Frequency", "Float4", "Hz"),
            ("Status/TransferCount", "Int4", ""),
        ],
        "protocols": ["Modbus", "MQTT"],
    },
    "Electrical/Transfer/STS": {
        "label": "static transfer switch",
        "points": [
            ("Source1/Available", "Boolean", ""), ("Source2/Available", "Boolean", ""), ("Status/OnSource1", "Boolean", ""),
            ("Status/OnSource2", "Boolean", ""), ("Status/Preferred", "Int4", ""), *phases("Output/Current", "A"),
            *phases("Output/Voltage", "V"), ("Output/LoadPercent", "Float4", "%"), ("Status/TransferCount", "Int4", ""),
        ],
        "protocols": ["Modbus", "SNMP", "MQTT"],
    },
    "Electrical/Generator/Generator": {
        "label": "standby generator",
        "points": [
            ("Status/Running", "Boolean", ""), ("Status/InAuto", "Boolean", ""), ("Status/Fault", "Boolean", ""),
            ("Status/NotInAuto", "Boolean", ""), ("Engine/Speed", "Float4", "rpm"), ("Engine/OilPressure", "Float4", "kPa"),
            ("Engine/CoolantTemperature", "Float4", "°C"), ("Engine/RunHours", "Float8", "h"), ("Engine/StartCount", "Int4", ""),
            ("Fuel/LevelPercent", "Float4", "%"), ("Battery/Voltage", "Float4", "V"), *phases("Output/Voltage", "V"),
            *phases("Output/Current", "A"), ("Output/ActiveKW", "Float4", "kW"), ("Output/Frequency", "Float4", "Hz"),
        ],
        "protocols": ["Modbus", "MQTT"],
    },
    "Electrical/Battery/BatteryMonitor": {
        "label": "battery string monitor",
        "points": [
            ("String/Voltage", "Float4", "V"), ("String/Current", "Float4", "A"), ("String/Temperature", "Float4", "°C"),
            ("String/RippleCurrent", "Float4", "A"), ("Cells/MinVoltage", "Float4", "V"), ("Cells/MaxVoltage", "Float4", "V"),
            ("Cells/MaxResistance", "Float4", "mOhm"), ("Status/Alarm", "Boolean", ""),
        ],
        "protocols": ["Modbus", "SNMP", "MQTT"],
    },
    "Mechanical/Cooling/CRAH": {
        "label": "computer room air handler",
        "points": [
            ("Status/UnitOn", "Boolean", ""), ("Status/Alarm", "Boolean", ""), ("Status/FilterAlarm", "Boolean", ""),
            ("Air/SupplyTemperature", "Float4", "°C"), ("Air/ReturnTemperature", "Float4", "°C"), ("Air/SupplySetpoint", "Float4", "°C"),
            ("Air/ReturnHumidity", "Float4", "%"), ("Fan/SpeedPercent", "Float4", "%"), ("Water/ValvePercent", "Float4", "%"),
            ("Water/SupplyTemperature", "Float4", "°C"), ("Water/ReturnTemperature", "Float4", "°C"),
        ],
        "protocols": ["Modbus", "BACnet", "SNMP", "MQTT"],
    },
    "Mechanical/Cooling/CRAC": {
        "label": "computer room air conditioner",
        "points": [
            ("Status/UnitOn", "Boolean", ""), ("Status/Alarm", "Boolean", ""), ("Status/CompressorRunning", "Boolean", ""),
            ("Status/HighHeadPressure", "Boolean", ""), ("Air/SupplyTemperature", "Float4", "°C"), ("Air/ReturnTemperature", "Float4", "°C"),
            ("Air/SupplySetpoint", "Float4", "°C"), ("Air/ReturnHumidity", "Float4", "%"), ("Fan/SpeedPercent", "Float4", "%"),
            ("Compressor/CapacityPercent", "Float4", "%"),
        ],
        "protocols": ["Modbus", "BACnet", "SNMP", "MQTT"],
    },
    "Mechanical/Plant/Chiller": {
        "label": "chiller",
        "points": [
            ("Status/Running", "Boolean", ""), ("Status/Alarm", "Boolean", ""), ("Status/Enabled", "Boolean", ""),
            ("ChilledWater/SupplyTemperature", "Float4", "°C"), ("ChilledWater/ReturnTemperature", "Float4", "°C"),
            ("ChilledWater/Setpoint", "Float4", "°C"), ("Condenser/EnteringTemperature", "Float4", "°C"),
            ("Condenser/LeavingTemperature", "Float4", "°C"), ("Capacity/LoadPercent", "Float4", "%"), ("Power/ActiveKW", "Float4", "kW"),
        ],
        "protocols": ["Modbus", "BACnet", "MQTT"],
    },
    "Mechanical/Plant/Pump": {
        "label": "pump with VFD",
        "points": [
            ("Status/Running", "Boolean", ""), ("Status/Fault", "Boolean", ""), ("Status/InAuto", "Boolean", ""),
            ("Drive/SpeedPercent", "Float4", "%"), ("Drive/Frequency", "Float4", "Hz"), ("Drive/Current", "Float4", "A"),
            ("Drive/ActiveKW", "Float4", "kW"), ("Process/DifferentialPressure", "Float4", "kPa"),
        ],
        "protocols": ["Modbus", "BACnet", "MQTT"],
    },
    "Mechanical/Plant/CoolingTower": {
        "label": "cooling tower",
        "points": [
            ("Status/Running", "Boolean", ""), ("Status/Fault", "Boolean", ""), ("Fan/SpeedPercent", "Float4", "%"),
            ("Water/BasinTemperature", "Float4", "°C"), ("Water/SupplyTemperature", "Float4", "°C"), ("Water/ReturnTemperature", "Float4", "°C"),
            ("Water/BasinLevelLow", "Boolean", ""),
        ],
        "protocols": ["Modbus", "BACnet", "MQTT"],
    },
    "Mechanical/Liquid/CDU": {
        "label": "coolant distribution unit for liquid cooling",
        "points": [
            ("Status/Running", "Boolean", ""), ("Status/Alarm", "Boolean", ""), ("Status/LeakDetected", "Boolean", ""),
            ("Secondary/SupplyTemperature", "Float4", "°C"), ("Secondary/ReturnTemperature", "Float4", "°C"),
            ("Secondary/SupplySetpoint", "Float4", "°C"), ("Secondary/FlowRate", "Float4", "L/min"),
            ("Secondary/DifferentialPressure", "Float4", "kPa"), ("Primary/SupplyTemperature", "Float4", "°C"),
            ("Primary/ValvePercent", "Float4", "%"), ("Pumps/SpeedPercent", "Float4", "%"), ("Reservoir/LevelPercent", "Float4", "%"),
        ],
        "protocols": ["Modbus", "BACnet", "MQTT"],
    },
    "Environment/Sensors/TempHumidity": {
        "label": "temperature and humidity sensor",
        "points": [
            ("Temperature", "Float4", "°C"), ("Humidity", "Float4", "%"),
            ("DewPoint", "Float4", "°C",
             "243.12 * (log({[.]Humidity} / 100) + 17.62 * {[.]Temperature} / (243.12 + {[.]Temperature}))"
             " / (17.62 - (log({[.]Humidity} / 100) + 17.62 * {[.]Temperature} / (243.12 + {[.]Temperature})))"),
        ],
        "protocols": ["Modbus", "BACnet", "SNMP", "MQTT"],
    },
    "Environment/Sensors/LeakDetection": {
        "label": "leak detection controller",
        "points": [("Status/LeakDetected", "Boolean", ""), ("Status/CableFault", "Boolean", ""), ("Leak/DistanceMeters", "Float4", "m"), ("Leak/Zone", "Int4", "")],
        "protocols": ["Modbus", "BACnet", "SNMP", "MQTT"],
    },
    "Environment/LifeSafety/FirePanel": {
        "label": "fire alarm panel interface (monitor only)",
        "points": [
            ("Status/Alarm", "Boolean", ""), ("Status/Trouble", "Boolean", ""), ("Status/Supervisory", "Boolean", ""),
            ("Status/PreactionReleased", "Boolean", ""), ("Status/AbortActive", "Boolean", ""),
        ],
        "protocols": ["Modbus", "BACnet", "MQTT"],
    },
}

FAMILIES = {
    "datacenter-electrical.json": "Electrical/",
    "datacenter-mechanical.json": "Mechanical/",
    "datacenter-environment.json": "Environment/",
}

PROTOCOL_HELP = {
    "Modbus": (
        "Addr_",
        "Modbus TCP through the Ignition Modbus driver. Fill each Addr_ parameter with the Ignition Modbus address from the "
        "manufacturer's register map, for example HRF<register>, HRUS<register>, HRS<register>:<even length>, or C<coil>. "
        "Add <unit>. in front when the map needs a unit id. Empty parameters leave the member Bad. Make an OEM child that sets "
        "the defaults once, so every instance of that model inherits them.",
    ),
    "BACnet": (
        "Obj_",
        "BACnet/IP through the Ignition BACnet driver. Fill each Obj_ parameter with the object item path as shown when you "
        "browse the device in the OPC browser. Take object types and instances from the vendor's BACnet points list.",
    ),
    "SNMP": (
        "Oid_",
        "SNMP through a third-party SNMP driver module, such as Kymera. Fill each Oid_ parameter with the OID from the vendor's "
        "MIB, including the instance suffix (.0 for scalars). Check the item path format against your driver's documentation.",
    ),
    "MQTT": (
        "",
        "MQTT Sparkplug B through Cirrus Link MQTT Engine. Members are reference tags pointing at the metrics MQTT Engine creates "
        "under [MQTT Engine]Edge Nodes/<group>/<edge node>/<device>/. Metric names are assumed to match the member paths. "
        "If the edge publishes its own UDT through MQTT Transmission, MQTT Engine creates that definition instead.",
    ),
}

RFC1628 = "1.3.6.1.2.1.33.1"
RFC_SCALED = {"tenth": {"scaleMode": "Linear", "rawLow": 0.0, "rawHigh": 10.0, "scaledLow": 0.0, "scaledHigh": 1.0}}
# path -> (OID suffix under upsObjects, scale) from RFC 1628. Table entries carry the line index.
RFC1628_MAP = {
    "Info/Manufacturer": ("1.1.0", None),
    "Info/Model": ("1.2.0", None),
    "Info/Firmware": ("1.3.0", None),
    "Battery/SecondsOnBattery": ("2.2.0", None),
    "Battery/RuntimeMinutes": ("2.3.0", None),
    "Battery/ChargePercent": ("2.4.0", None),
    "Battery/Voltage": ("2.5.0", "tenth"),
    "Battery/Current": ("2.6.0", "tenth"),
    "Battery/Temperature": ("2.7.0", None),
    "Input/Frequency": ("3.3.1.2.1", "tenth"),
    "Input/VoltageL1": ("3.3.1.3.1", None),
    "Input/VoltageL2": ("3.3.1.3.2", None),
    "Input/VoltageL3": ("3.3.1.3.3", None),
    "Input/CurrentL1": ("3.3.1.4.1", "tenth"),
    "Input/CurrentL2": ("3.3.1.4.2", "tenth"),
    "Input/CurrentL3": ("3.3.1.4.3", "tenth"),
    "Output/Frequency": ("4.2.0", "tenth"),
    "Output/VoltageL1": ("4.4.1.2.1", None),
    "Output/VoltageL2": ("4.4.1.2.2", None),
    "Output/VoltageL3": ("4.4.1.2.3", None),
    "Output/CurrentL1": ("4.4.1.3.1", "tenth"),
    "Output/CurrentL2": ("4.4.1.3.2", "tenth"),
    "Output/CurrentL3": ("4.4.1.3.3", "tenth"),
    "Status/AlarmCount": ("6.1.0", None),
}
RFC1628_EXTRA = [
    ("Output/PowerL1", "Int4", "W", "4.4.1.4.1"),
    ("Output/PowerL2", "Int4", "W", "4.4.1.4.2"),
    ("Output/PowerL3", "Int4", "W", "4.4.1.4.3"),
    ("Output/LoadPercentL1", "Int4", "%", "4.4.1.5.1"),
    ("Output/LoadPercentL2", "Int4", "%", "4.4.1.5.2"),
    ("Output/LoadPercentL3", "Int4", "%", "4.4.1.5.3"),
    ("Status/OutputSource", "Int4", "", "4.1.0"),
    ("Status/BatteryStatus", "Int4", "", "2.1.0"),
]
RFC1628_EXPR = {
    "Output/PowerKW": "({[.]PowerL1} + {[.]PowerL2} + {[.]PowerL3}) / 1000.0",
    "Output/LoadPercent": "max({[.]LoadPercentL1}, {[.]LoadPercentL2}, {[.]LoadPercentL3})",
    "Status/OnBattery": "{[.]OutputSource} = 5",
    "Status/OnBypass": "{[.]OutputSource} = 4",
    "Status/BatteryLow": "{[.]BatteryStatus} >= 3",
}


def key(path: str) -> str:
    return path.replace("/", "_")


def tree(members: dict[str, dict]) -> list[dict]:
    """Nest {"Folder/Name": props} into Ignition folders, keeping order."""

    root: list[dict] = []
    folders: dict[str, dict] = {}
    for path, props in members.items():
        parts = path.split("/")
        siblings = root
        for depth in range(len(parts) - 1):
            folder_path = "/".join(parts[: depth + 1])
            if folder_path not in folders:
                folders[folder_path] = {"name": parts[depth], "tagType": "Folder", "tags": []}
                siblings.append(folders[folder_path])
            siblings = folders[folder_path]["tags"]
        siblings.append({"name": parts[-1], "tagType": "AtomicTag", **props})
    return root


def udt(name: str, parent: str, documentation: str, parameters: dict, members: dict[str, dict]) -> dict:
    node: dict = {"name": name, "tagType": "UdtType", "typeId": parent, "documentation": documentation}
    if parameters:
        node["parameters"] = parameters
    node["tags"] = tree(members)
    return node


def param(value: str = "") -> dict:
    return {"dataType": "String", "value": value}


def _words(path: str) -> str:
    leaf = path.split("/")[-1]
    leaf = re.sub(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9])(?=[A-Za-z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", leaf)
    parts = []
    for word in leaf.replace("_", " ").split():
        parts.append(word if word.isupper() or any(c.isdigit() for c in word) else word.lower())
    text = " ".join(parts)
    return f"{path.split('/')[0]}, {text}" if "/" in path else text[:1].upper() + text[1:]


# Shared Device members. Class points get a generated sentence instead.
POINT_DOC = {
    "CommOK": "Placeholder. Each protocol child replaces this with a check that one live member has Good quality.",
    "AlarmSummary": "Placeholder for a single device alarm bit. A site standard can alarm on it.",
    "Info/Manufacturer": "Manufacturer name, when the device reports it. Not required for an equipment match.",
    "Info/Model": "Model name, when the device reports it. Not required for an equipment match.",
    "Info/SerialNumber": "Serial number, when the device reports it. Not required for an equipment match.",
    "Info/Firmware": "Firmware revision, when the device reports it. Not required for an equipment match.",
}


def point_doc(path: str, unit: str, *, calculated: bool = False, address: str = "") -> str:
    """One sentence for the Ignition member tooltip. It describes the generic point, never a guessed address."""

    text = _words(path)
    text = text[0].upper() + text[1:]
    if unit:
        text += f". Unit {unit}"
    text += "."
    if path in POINT_DOC:
        return f"{text} {POINT_DOC[path]}"
    if calculated:
        return f"{text} Calculated from other members in this type."
    if address:
        return f"{text} {address}"
    return f"{text} Generic data center point. The device address is filled in on a protocol child, from the manufacturer's own map."


def base_member(point: tuple) -> dict:
    path, data_type, unit = point[:3]
    calculated = len(point) > 3
    props: dict = {"valueSource": "memory", "dataType": data_type, "readOnly": True}
    if calculated:
        props = {"valueSource": "expr", "dataType": data_type, "expression": point[3]}
    if unit:
        props["engUnit"] = unit
    props["documentation"] = point_doc(path, unit, calculated=calculated)
    return props


def common_type() -> dict:
    return udt(
        "Device",
        "",
        "Shared base for every data center device. Parameters say which connection and location an instance belongs to. "
        "CommOK and AlarmSummary are placeholders here. Protocol children calculate CommOK from a live member.",
        {"DeviceName": param(), "Site": param(), "Building": param(), "Room": param(), "AssetTag": param()},
        {path: base_member((path, kind, unit)) for path, kind, unit in COMMON},
    )


def class_type(type_path: str, spec: dict) -> dict:
    name = type_path.split("/")[-1]
    return udt(
        name,
        f"{BASE}/Common/Device",
        f"Protocol-neutral point list for a {spec['label']}. Members here are read-only memory placeholders. Use a protocol "
        f"child ({', '.join(name + '_' + p for p in spec['protocols'])}) for live data. Generic DCIM/EPMS points, not taken "
        "from a manufacturer.",
        {},
        {point[0]: base_member(point) for point in spec["points"]},
    )


def live_points(spec: dict) -> list[tuple]:
    return [(path, kind, unit) for path, kind, unit in COMMON if path != "CommOK"] + [p for p in spec["points"] if len(p) == 3]


def first_live(spec: dict) -> str:
    return next(p[0] for p in spec["points"] if len(p) == 3)


def comm_ok(spec: dict) -> dict:
    member = first_live(spec)
    return {
        "valueSource": "expr",
        "expression": f"isGood({{[.]{member}}})",
        "documentation": f"True when {member} has Good quality.",
    }


def protocol_type(type_path: str, spec: dict, protocol: str) -> dict:
    name = type_path.split("/")[-1]
    prefix, help_text = PROTOCOL_HELP[protocol]
    members: dict[str, dict] = {"CommOK": comm_ok(spec)}
    parameters: dict[str, dict] = {}
    if protocol == "MQTT":
        parameters = {"MqttProvider": param("MQTT Engine"), "SpGroup": param(), "SpEdgeNode": param(), "SpDevice": param()}
        for path, _, _ in live_points(spec):
            members[path] = {"valueSource": "reference", "sourceTagPath": bind_parameters(f"[{{MqttProvider}}]Edge Nodes/{{SpGroup}}/{{SpEdgeNode}}/{{SpDevice}}/{path}"), "readOnly": True}
    else:
        parameters = {"OPCServer": param(OPC_SERVER)}
        for path, _, _ in live_points(spec):
            parameters[prefix + key(path)] = param()
            members[path] = {
                "valueSource": "opc",
                "opcServer": {"bindType": "parameter", "binding": "{OPCServer}"},
                "opcItemPath": bind_parameters(f"ns=1;s=[{{DeviceName}}]{{{prefix + key(path)}}}"),
                "readOnly": True,
            }
    return udt(f"{name}_{protocol}", f"{BASE}/{type_path}", help_text, parameters, members)


def unit_of(path: str) -> str:
    for point_path, _kind, unit in COMMON:
        if point_path == path:
            return unit
    for spec in CLASSES.values():
        for point in spec["points"]:
            if point[0] == path:
                return point[2]
    return ""


def _rfc_doc(path: str, unit: str, suffix: str, scaled: bool) -> str:
    scale = " The MIB reports this in tenths, and the member scales it to the unit above." if scaled else ""
    return point_doc(path, unit, address=f"OID {RFC1628}.{suffix} from the IETF UPS-MIB, RFC 1628.{scale}")


def rfc1628_type() -> dict:
    members: dict[str, dict] = {
        "CommOK": {
            "valueSource": "expr",
            "expression": "isGood({[.]Output/VoltageL1})",
            "documentation": "True when Output/VoltageL1 has Good quality.",
        }
    }
    opc = {"opcServer": {"bindType": "parameter", "binding": "{OPCServer}"}}
    for path, (suffix, scale) in RFC1628_MAP.items():
        unit = unit_of(path)
        members[path] = {
            "valueSource": "opc",
            **opc,
            "opcItemPath": bind_parameters(f"ns=1;s=[{{DeviceName}}]{RFC1628}.{suffix}"),
            "readOnly": True,
            "documentation": _rfc_doc(path, unit, suffix, bool(scale)),
            **(RFC_SCALED[scale] if scale else {}),
        }
    for path, kind, unit, suffix in RFC1628_EXTRA:
        members[path] = {
            "valueSource": "opc",
            "dataType": kind,
            **opc,
            "opcItemPath": bind_parameters(f"ns=1;s=[{{DeviceName}}]{RFC1628}.{suffix}"),
            "readOnly": True,
            "documentation": _rfc_doc(path, unit, suffix, False),
            **({"engUnit": unit} if unit else {}),
        }
    for path, expression in RFC1628_EXPR.items():
        members[path] = {"valueSource": "expr", "expression": expression, "documentation": point_doc(path, "", calculated=True) + " Uses the RFC 1628 readings on this type."}
    ordered = {path: members[path] for path in sorted(members, key=lambda p: (p.split("/")[0] != "CommOK", p.split("/")[0]))}
    return udt(
        "UPS_SNMP_RFC1628",
        f"{BASE}/Electrical/UPS/UPS",
        "UPS over SNMP using the standard IETF UPS-MIB (RFC 1628, base OID 1.3.6.1.2.1.33). OIDs, units, and status codes are "
        "from the RFC. Values in tenths (battery voltage and current, frequencies, line currents) are scaled to whole units. "
        "Input and output lines use table index 1, 2, 3. Serial number, apparent power, and replace-battery are not in RFC 1628 "
        "and stay placeholders; take them from the vendor MIB. The item path format depends on your SNMP driver module. "
        "Confirm the UPS card implements RFC 1628 before relying on it.",
        {"OPCServer": param(OPC_SERVER)},
        ordered,
    )


def place(root: list[dict], folder_path: str, node: dict) -> None:
    siblings = root
    for part in folder_path.split("/"):
        folder = next((item for item in siblings if item["name"] == part and item["tagType"] == "Folder"), None)
        if folder is None:
            folder = {"name": part, "tagType": "Folder", "tags": []}
            siblings.append(folder)
        siblings = folder["tags"]
    siblings.append(node)


def document(prefix: str = "") -> dict:
    root: list[dict] = []
    place(root, f"{BASE}/Common", common_type())
    for type_path, spec in CLASSES.items():
        if not type_path.startswith(prefix):
            continue
        folder = f"{BASE}/" + "/".join(type_path.split("/")[:-1])
        place(root, folder, class_type(type_path, spec))
        for protocol in spec["protocols"]:
            place(root, folder, protocol_type(type_path, spec, protocol))
        if type_path == "Electrical/UPS/UPS":
            place(root, folder, rfc1628_type())
    return {"name": "_types_", "tagType": "Folder", "tags": root}


EQUIPMENT = ROOT / "library" / "equipment" / "datacenter"
DEVICE_PARAMETERS = ("DeviceName", "Site", "Building", "Room", "AssetTag")


def point_id(path: str) -> str:
    return path.replace("/", ".").lower()


def equipment_definition(type_path: str, spec: dict) -> dict:
    """The equipment contract for one class: its point list, data types, and location parameters.

    Class points are required. The shared Device points are listed but not
    required, so they are never counted as unexpected extras. There are no
    approved mappings: device addresses are signed off per OEM child instead.
    """

    family = type_path.split("/")[0].lower()
    name = type_path.split("/")[-1]
    title = spec["label"].strip()
    title = title[:1].upper() + title[1:]
    points = [
        {"id": point_id(path), "name": path, "dataType": kind, "unit": unit, "access": "read", "required": False, "mappingRequired": False}
        for path, kind, unit in COMMON
    ] + [
        {"id": point_id(point[0]), "name": point[0], "dataType": point[1], "unit": point[2], "access": "read", "required": True, "mappingRequired": False}
        for point in spec["points"]
    ]
    return {
        "schemaVersion": "1.0",
        "id": f"datacenter.{family}.{name.lower()}",
        "version": "1.0.0",
        "name": title,
        "description": (
            f"Generic point list for a {spec['label']}. Protocol children: {', '.join(spec['protocols'])}. "
            "No manufacturer addresses are included. This definition stays draft until a person approves the point list."
        ),
        "family": family,
        "equipmentType": name.lower(),
        "parentId": None,
        "approvalStatus": "draft",
        "faceplateRef": f"faceplate.datacenter.{family}.{name.lower()}",
        "parameters": {key: {"type": "string", "required": False} for key in DEVICE_PARAMETERS},
        "points": points,
        "approvedMappings": [],
        "approvedExtensionNames": [],
    }


def write_equipment() -> None:
    """Write draft definitions. A person's approval is kept only while the contract is unchanged."""

    EQUIPMENT.mkdir(parents=True, exist_ok=True)
    for type_path, spec in CLASSES.items():
        fresh = equipment_definition(type_path, spec)
        path = EQUIPMENT / f"{fresh['id']}.json"
        if path.exists():
            current = json.loads(path.read_text(encoding="utf-8"))
            same = {k: v for k, v in current.items() if k != "approvalStatus"} == {k: v for k, v in fresh.items() if k != "approvalStatus"}
            if same:
                continue
            if current.get("approvalStatus") == "approved":
                print(f"{path.relative_to(ROOT)}: the contract changed, so its approval is void. It is a draft again.")
        path.write_text(json.dumps(fresh, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(path.relative_to(ROOT))


FACEPLATES = ROOT / "library" / "faceplates"


def write_faceplates() -> None:
    """One monitoring contract per class. The synthetic example file in this folder is left alone."""

    FACEPLATES.mkdir(parents=True, exist_ok=True)
    for type_path, spec in CLASSES.items():
        fresh = equipment_definition(type_path, spec)
        plate = {
            "schemaVersion": "1.0",
            "id": fresh["faceplateRef"],
            "version": "1.0.0",
            "equipmentType": fresh["equipmentType"],
            "approvalStatus": "draft",
            "pathParameter": "tagPath",
            "reads": [point["id"] for point in fresh["points"]],
            "writes": [],
            "note": (
                f"Monitoring only. The generated Perspective view is Faceplates/DataCenter/{type_path} "
                "and reads every member relative to tagPath. Draft until a person reviews it."
            ),
        }
        path = FACEPLATES / f"{plate['id']}.json"
        if path.exists():
            current = json.loads(path.read_text(encoding="utf-8"))
            same = {k: v for k, v in current.items() if k != "approvalStatus"} == {k: v for k, v in plate.items() if k != "approvalStatus"}
            if same:
                continue
            if current.get("approvalStatus") == "approved":
                print(f"{path.relative_to(ROOT)}: the contract changed, so its approval is void. It is a draft again.")
        path.write_text(json.dumps(plate, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(path.relative_to(ROOT))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    outputs = {"datacenter-all.json": "", **FAMILIES}
    for filename, prefix in outputs.items():
        path = OUT / filename
        path.write_text(json.dumps(document(prefix), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(path.relative_to(ROOT))
    write_equipment()
    write_faceplates()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
