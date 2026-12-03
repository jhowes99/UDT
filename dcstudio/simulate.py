"""Deterministic equipment scenarios on contract points.

Nothing here talks to a gateway, a PLC, or a tag. A scenario is a list of
events applied in order. The same file always gives the same trace. It is an
engineering preview, not an electrical study or control logic.

Equipment state, highest priority first: unavailable, communication_failure,
stale, normal. Point quality uses Ignition names: Good, Bad_NotConnected,
Bad_Stale.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dcstudio.equipment import EquipmentDefinition

GOOD = "Good"
NOT_CONNECTED = "Bad_NotConnected"
STALE = "Bad_Stale"

NORMAL = "normal"
COMM_FAILURE = "communication_failure"
STALE_STATE = "stale"
UNAVAILABLE = "unavailable"

EVENTS = frozenset({"set", "comm_loss", "restore", "stale", "unavailable", "available", "hold"})
LABEL = "Simulated. No gateway, device, or production tag was read or written."

_PYTHON_TYPES = {
    "Boolean": (bool,),
    "String": (str,),
    "Int1": (int,), "Int2": (int,), "Int4": (int,), "Int8": (int,),
    "Float4": (int, float), "Float8": (int, float),
}


@dataclass
class _Point:
    value: Any
    quality: str


def load_scenario(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must hold a JSON object.")
    return data


def _check_value(definition: EquipmentDefinition, point_id: str, value: Any) -> None:
    point = definition.point(point_id)
    if point is None:
        raise ValueError(f"Point {point_id} is not on {definition.id}.")
    allowed = _PYTHON_TYPES.get(point.data_type)
    if allowed is None:
        raise ValueError(f"Point {point_id} has data type {point.data_type}, which the simulator does not model.")
    if isinstance(value, bool) and bool not in allowed:
        raise ValueError(f"Point {point_id} is {point.data_type}. {value!r} is a Boolean.")
    if not isinstance(value, allowed):
        raise ValueError(f"Point {point_id} is {point.data_type}. {value!r} does not fit.")


def run_scenario(scenario: dict[str, Any], definition: EquipmentDefinition) -> dict[str, Any]:
    if scenario.get("definitionId") != definition.id:
        raise ValueError(f"Scenario is for {scenario.get('definitionId')!r}, not {definition.id}.")
    initial = scenario.get("initial") or {}
    for point in definition.points:
        if point.required and point.id not in initial:
            raise ValueError(f"Initial state is missing required point {point.id}.")
    for point_id, value in initial.items():
        _check_value(definition, point_id, value)

    points = {point_id: _Point(value, GOOD) for point_id, value in initial.items()}
    flags = {"connected": True, "available": True}
    trace = [_snapshot(0, {"event": "initial"}, points, flags, None)]
    for index, event in enumerate(scenario.get("steps") or [], start=1):
        kind = event.get("event")
        if kind not in EVENTS:
            raise ValueError(f"Step {index} event {kind!r} is not one of {sorted(EVENTS)}.")
        note = _apply(kind, event, points, flags, definition, index)
        trace.append(_snapshot(index, event, points, flags, note))

    results = [_assert(expect, trace) for expect in scenario.get("expect") or []]
    return {
        "scenarioId": scenario.get("scenarioId"),
        "equipmentId": scenario.get("equipmentId"),
        "definitionId": definition.id,
        "label": LABEL,
        "synthetic": bool(scenario.get("synthetic", False)),
        "trace": trace,
        "assertions": results,
        "passed": all(item["passed"] for item in results),
    }


def _apply(kind: str, event: dict[str, Any], points: dict[str, _Point], flags: dict[str, bool], definition: EquipmentDefinition, index: int) -> str | None:
    if kind == "set":
        point_id = str(event.get("point"))
        _check_value(definition, point_id, event.get("value"))
        if not flags["connected"]:
            return f"Value for {point_id} not received: communication is lost."
        points[point_id] = _Point(event["value"], GOOD)
    elif kind == "comm_loss":
        flags["connected"] = False
        for point in points.values():
            point.quality = NOT_CONNECTED
    elif kind == "restore":
        flags["connected"] = True
        for point in points.values():
            point.quality = GOOD
    elif kind == "stale":
        point_id = str(event.get("point"))
        if point_id not in points:
            raise ValueError(f"Step {index} marks unknown point {point_id} stale.")
        if flags["connected"]:
            points[point_id].quality = STALE
    elif kind == "unavailable":
        flags["available"] = False
    elif kind == "available":
        flags["available"] = True
    return None


def _state(points: dict[str, _Point], flags: dict[str, bool]) -> str:
    if not flags["available"]:
        return UNAVAILABLE
    if not flags["connected"]:
        return COMM_FAILURE
    if any(point.quality == STALE for point in points.values()):
        return STALE_STATE
    return NORMAL


def _snapshot(step: int, event: dict[str, Any], points: dict[str, _Point], flags: dict[str, bool], note: str | None) -> dict[str, Any]:
    snapshot = {
        "step": step,
        "event": copy.deepcopy(event),
        "state": _state(points, flags),
        "points": {point_id: {"value": point.value, "quality": point.quality} for point_id, point in sorted(points.items())},
    }
    if note:
        snapshot["note"] = note
    return snapshot


def _assert(expect: dict[str, Any], trace: list[dict[str, Any]]) -> dict[str, Any]:
    step = expect.get("step")
    if not isinstance(step, int) or not 0 <= step < len(trace):
        return {"expect": expect, "actual": None, "passed": False, "reason": f"Step {step!r} is not in the trace."}
    snapshot = trace[step]
    actual: dict[str, Any] = {}
    passed = True
    if "state" in expect:
        actual["state"] = snapshot["state"]
        passed &= snapshot["state"] == expect["state"]
    if "point" in expect:
        point = snapshot["points"].get(expect["point"])
        actual["point"] = point
        if point is None:
            passed = False
        else:
            if "value" in expect:
                passed &= point["value"] == expect["value"]
            if "quality" in expect:
                passed &= point["quality"] == expect["quality"]
    return {"expect": expect, "actual": actual, "passed": bool(passed)}
