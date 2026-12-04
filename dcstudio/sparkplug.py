"""An MQTT UDT from a Sparkplug B birth certificate.

A device announces every metric it publishes, with its data type, in its
DBIRTH message. Building the UDT from that message means the member names and
types are the device's own, not a guess. Accepted inputs:

* a decoded Sparkplug B payload as JSON: {"timestamp", "metrics": [{"name", "datatype"}], "seq"}
* a list of those payloads, or {"messages": [...]}
* an Ignition tag export of the device folder under MQTT Engine's Edge Nodes

Members become reference tags under
[{MqttProvider}]Edge Nodes/{SpGroup}/{SpEdgeNode}/{SpDevice}/<metric>, the
same pattern as the library's _MQTT types.
"""

from __future__ import annotations

from typing import Any

from dcstudio.ignition import IgnitionNode, bind_parameters, effective_node, members_of, parameter_keys

SPARKPLUG_TYPES = {
    1: "Int1", 2: "Int2", 3: "Int4", 4: "Int8", 5: "Int2", 6: "Int4", 7: "Int8", 8: "Int8",
    9: "Float4", 10: "Float8", 11: "Boolean", 12: "String", 13: "DateTime", 14: "String", 15: "String",
}
SPARKPLUG_NAMES = {
    "int8": "Int1", "int16": "Int2", "int32": "Int4", "int64": "Int8", "uint8": "Int2", "uint16": "Int4", "uint32": "Int8",
    "uint64": "Int8", "float": "Float4", "double": "Float8", "boolean": "Boolean", "string": "String", "datetime": "DateTime",
    "text": "String", "uuid": "String",
}
IGNITION_TYPES = {"Boolean", "Int1", "Int2", "Int4", "Int8", "Float4", "Float8", "String", "DateTime"}
SKIP_PREFIXES = ("Node Control/", "Device Control/", "Properties/")
SKIP_NAMES = {"bdSeq"}
SOURCE = "[{MqttProvider}]Edge Nodes/{SpGroup}/{SpEdgeNode}/{SpDevice}/"
SP_PARAMETERS = {"MqttProvider": "MQTT Engine", "SpGroup": "", "SpEdgeNode": "", "SpDevice": ""}
MAX_METRICS = 2000


class SparkplugError(ValueError):
    pass


def read_metrics(document: Any) -> list[dict[str, str]]:
    """Metric name and Ignition data type, in the order the device sent them."""

    payloads: list[Any]
    if isinstance(document, list):
        payloads = document
    elif isinstance(document, dict) and isinstance(document.get("messages"), list):
        payloads = document["messages"]
    else:
        payloads = [document]
    found: dict[str, str] = {}
    notes: list[str] = []
    for payload in payloads:
        if isinstance(payload, dict) and isinstance(payload.get("payload"), dict):
            payload = payload["payload"]
        if isinstance(payload, dict) and isinstance(payload.get("metrics"), list):
            for metric in payload["metrics"]:
                if not isinstance(metric, dict) or not metric.get("name"):
                    continue
                name = str(metric["name"]).strip("/")
                found[name] = _sparkplug_type(metric, notes)
        elif isinstance(payload, dict) and isinstance(payload.get("tags"), list):
            _walk_tags(payload, "", found)
    metrics = [{"name": name, "dataType": kind} for name, kind in found.items() if name not in SKIP_NAMES and not name.startswith(SKIP_PREFIXES)]
    if not metrics:
        raise SparkplugError("No metrics found. Paste a decoded DBIRTH payload (JSON with a metrics list) or an MQTT Engine tag export.")
    if len(metrics) > MAX_METRICS:
        raise SparkplugError(f"{len(metrics)} metrics is more than {MAX_METRICS}. Split the device.")
    return metrics


def _sparkplug_type(metric: dict[str, Any], notes: list[str]) -> str:
    raw = metric.get("datatype", metric.get("dataType", metric.get("type")))
    if isinstance(raw, int):
        return SPARKPLUG_TYPES.get(raw, "String")
    text = str(raw or "").strip()
    if text in IGNITION_TYPES:
        return text
    return SPARKPLUG_NAMES.get(text.lower(), "String")


def _walk_tags(node: dict[str, Any], prefix: str, found: dict[str, str]) -> None:
    for child in node.get("tags", []) or []:
        name = str(child.get("name", ""))
        path = f"{prefix}/{name}" if prefix else name
        if child.get("tagType") == "AtomicTag":
            kind = str(child.get("dataType") or "String")
            found[path] = kind if kind in IGNITION_TYPES else "String"
        elif child.get("tagType") in {"Folder", None}:
            _walk_tags(child, path, found)


def plan_udt(metrics: list[dict[str, str]], name: str, parent: str, types: dict[str, IgnitionNode]) -> dict[str, Any]:
    """The UdtType node, plus what matched the parent's points and what is new."""

    if parent and parent not in types:
        raise SparkplugError(f"Parent {parent!r} is not in the open UDT list.")
    inherited = {m.path: m for m in members_of(effective_node(types, parent))} if parent else {}
    declared = parameter_keys(effective_node(types, parent)) if parent else {}
    root: dict[str, Any] = {"name": name, "tagType": "UdtType", "typeId": parent, "parameters": {}, "tags": []}
    for key, default in SP_PARAMETERS.items():
        if key not in declared:
            root["parameters"][key] = {"dataType": "String", "value": default}
    if not root["parameters"]:
        del root["parameters"]
    matched, added, retyped = [], [], []
    for metric in metrics:
        path = metric["name"]
        member: dict[str, Any] = {"valueSource": "reference", "sourceTagPath": bind_parameters(SOURCE + path), "readOnly": True}
        existing = inherited.get(path)
        if existing is None:
            member["dataType"] = metric["dataType"]
            added.append(path)
        else:
            matched.append(path)
            if existing.data_type and existing.data_type != metric["dataType"]:
                member["dataType"] = metric["dataType"]
                retyped.append({"path": path, "parent": existing.data_type, "device": metric["dataType"]})
        _place(root["tags"], path.split("/"), member)
    if inherited and "CommOK" in inherited and "CommOK" not in matched and metrics:
        first = next((m["name"] for m in metrics if m["name"] in inherited), metrics[0]["name"])
        _place(root["tags"], ["CommOK"], {"valueSource": "expr", "expression": f"isGood({{[.]{first}}})"})
    if not root["tags"]:
        del root["tags"]
    unbound = [path for path, m in inherited.items() if m.tag_type == "AtomicTag" and path not in matched and path not in {"CommOK", "AlarmSummary"}
               and m.value_source not in {"expr"}]
    return {"node": root, "matched": matched, "added": added, "retyped": retyped, "unbound": unbound, "metricCount": len(metrics)}


def _place(tags: list[dict[str, Any]], parts: list[str], member: dict[str, Any]) -> None:
    if len(parts) == 1:
        tags.append({"name": parts[0], "tagType": "AtomicTag", **member})
        return
    folder = next((t for t in tags if t["name"] == parts[0] and t["tagType"] == "Folder"), None)
    if folder is None:
        folder = {"name": parts[0], "tagType": "Folder", "tags": []}
        tags.append(folder)
    _place(folder["tags"], parts[1:], member)


def as_document(node: dict[str, Any], folder: str) -> dict[str, Any]:
    tags: list[dict[str, Any]] = [node]
    for part in reversed([p for p in folder.split("/") if p]):
        tags = [{"name": part, "tagType": "Folder", "tags": tags}]
    return {"name": "_types_", "tagType": "Folder", "tags": tags}
