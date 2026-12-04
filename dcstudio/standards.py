"""Alarm and history standards per equipment class.

A standards file names, per UDT, which members carry which alarms and which
members keep history. Status alarms use static setpoints. Analog limits are
UDT parameters with a starting value, used through an Expression binding:
Ignition drops an alarm whose setpoint uses a parameter binding.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dcstudio.ignition import IgnitionNode, members_of, parameter_keys
from dcstudio.validation import INFO, WARNING, Issue

FORMAT = "dcstudio-standards/1"
MODES = frozenset({"Equality", "NotEqual", "AboveValue", "BelowValue"})
PRIORITIES = frozenset({"Diagnostic", "Low", "Medium", "High", "Critical"})


class StandardsError(ValueError):
    pass


def load_standards(directory: Path) -> dict[str, Any] | None:
    """Merge every *.standards.json in the folder. None when there are none."""

    files = sorted(directory.glob("*.standards.json")) if directory.is_dir() else []
    if not files:
        return None
    merged: dict[str, Any] = {"history": None, "types": {}, "files": []}
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("format") != FORMAT:
            raise StandardsError(f"{path.name} is not a {FORMAT} file.")
        for type_id, spec in (data.get("types") or {}).items():
            for alarm in spec.get("alarms") or []:
                _check_alarm(path.name, type_id, alarm)
            merged["types"][type_id] = spec
        merged["history"] = data.get("history") or merged["history"]
        merged["files"].append(path.name)
        merged["note"] = data.get("note", "")
        merged["status"] = data.get("status", "draft")
    return merged


def _check_alarm(file: str, type_id: str, alarm: dict[str, Any]) -> None:
    where = f"{file} {type_id} {alarm.get('member')}"
    if not alarm.get("member") or not alarm.get("name"):
        raise StandardsError(f"{where}: every alarm needs a member and a name.")
    if alarm.get("mode") not in MODES:
        raise StandardsError(f"{where}: mode must be one of {sorted(MODES)}.")
    if alarm.get("priority") not in PRIORITIES:
        raise StandardsError(f"{where}: priority must be one of {sorted(PRIORITIES)}.")
    if ("limit" in alarm) == ("setpointA" in alarm):
        raise StandardsError(f"{where}: give either setpointA or limit, not both.")


def alarm_json(alarm: dict[str, Any]) -> dict[str, Any]:
    """The Ignition alarm object for one standard alarm."""

    result = {"name": alarm["name"], "mode": alarm["mode"], "priority": alarm["priority"]}
    if "limit" in alarm:
        result["setpointA"] = {"bindType": "Expression", "value": "{" + alarm["limit"]["parameter"] + "}"}
    else:
        result["setpointA"] = float(alarm["setpointA"])
    return result


def history_members(node: IgnitionNode, standards: dict[str, Any]) -> list[Any]:
    rule = standards.get("history") or {}
    kinds = set(rule.get("dataTypes") or [])
    skip = set(rule.get("skipFolders") or [])
    return [
        member for member in members_of(node)
        if member.tag_type == "AtomicTag" and member.data_type in kinds and member.path.split("/")[0] not in skip
    ]


def _tag(node: IgnitionNode, path: str) -> IgnitionNode | None:
    """The tree node at a member path. members_of returns copies, so edits go here."""

    current: IgnitionNode | None = node
    for part in path.split("/"):
        current = next((child for child in current.children if child.name == part), None) if current else None
    return current


def _declared(type_id: str, types: dict[str, IgnitionNode]) -> set[str]:
    declared: set[str] = set()
    seen: set[str] = set()
    current: str | None = type_id
    while current and current in types and current not in seen:
        seen.add(current)
        declared |= set(parameter_keys(types[current]))
        current = types[current].type_id or None
    return declared


def check(types: dict[str, IgnitionNode], standards: dict[str, Any] | None) -> list[Issue]:
    """Warnings for standard alarms or history that a UDT lacks, info for limits at their starting value."""

    if not standards:
        return []
    issues: list[Issue] = []
    provider = (standards.get("history") or {}).get("parameter")
    for type_id, spec in standards["types"].items():
        node = types.get(type_id)
        if node is None:
            continue
        members = {member.path: member for member in members_of(node)}
        params = parameter_keys(node)
        for alarm in spec.get("alarms") or []:
            member = members.get(alarm["member"])
            if member is None:
                continue
            names = {item.get("name") for item in member.props.get("alarms") or [] if isinstance(item, dict)}
            if alarm["name"] not in names:
                issues.append(Issue(WARNING, "alarm-standard-missing", f"Standard alarm {alarm['name']!r} is not on this member. Use Apply standard.", f"{type_id}/{member.path}"))
            elif "limit" in alarm:
                limit = alarm["limit"]
                value = (params.get(limit["parameter"]) or {}).get("value")
                if value is not None and str(value) == str(limit["startingValue"]):
                    issues.append(Issue(INFO, "alarm-limit-starting-value", f"{limit['parameter']} is still the starting value {limit['startingValue']}. Confirm it for your site.", type_id))
        missing = [member.path for member in history_members(node, standards) if member.props.get("historyEnabled") is not True]
        if missing:
            issues.append(Issue(WARNING, "history-standard-missing", f"{len(missing)} point(s) do not keep history: {', '.join(missing[:4])}{' ...' if len(missing) > 4 else ''}. Use Apply standard.", type_id))
        if provider and missing == [] and provider not in _declared(type_id, types):
            issues.append(Issue(WARNING, "history-provider-missing", f"History is on but no {provider} parameter is declared.", type_id))
        if provider and provider in params and (params[provider] or {}).get("value") in (None, ""):
            issues.append(Issue(INFO, "history-provider-unset", f"{provider} is empty. Set it here or on each device to the historian your gateway uses.", type_id))
    return issues


def apply(types: dict[str, IgnitionNode], type_id: str, standards: dict[str, Any]) -> dict[str, Any]:
    """Add the standard alarms and history to one UDT. Keeps alarms it does not know about."""

    spec = standards["types"].get(type_id)
    if spec is None:
        raise StandardsError(f"No standard is written for {type_id}.")
    node = types[type_id]
    params = dict(parameter_keys(node))
    added_alarms, added_params, history = [], [], 0
    for alarm in spec.get("alarms") or []:
        tag = _tag(node, alarm["member"])
        if tag is None or tag.tag_type != "AtomicTag":
            continue
        current = [item for item in tag.props.get("alarms") or [] if isinstance(item, dict) and item.get("name") != alarm["name"]]
        tag.props["alarms"] = current + [alarm_json(alarm)]
        added_alarms.append(f"{alarm['member']}: {alarm['name']}")
        if "limit" in alarm and alarm["limit"]["parameter"] not in _declared(type_id, types) | set(params):
            params[alarm["limit"]["parameter"]] = {"dataType": "String", "value": str(alarm["limit"]["startingValue"])}
            added_params.append(alarm["limit"]["parameter"])
    provider = (standards.get("history") or {}).get("parameter")
    for member in history_members(node, standards):
        tag = _tag(node, member.path)
        if tag.props.get("historyEnabled") is not True:
            history += 1
        tag.props["historyEnabled"] = True
        if provider:
            tag.props["historyProvider"] = {"bindType": "parameter", "binding": "{" + provider + "}"}
    if provider and history_members(node, standards) and provider not in _declared(type_id, types):
        params[provider] = {"dataType": "String"}
        added_params.append(provider)
    if added_params:
        node.props["parameters"] = params
    return {"type": type_id, "alarms": added_alarms, "parameters": added_params, "historyTurnedOn": history}
