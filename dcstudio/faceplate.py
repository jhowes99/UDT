"""Faceplate contracts and previews.

A faceplate contract names the equipment points a view reads, by contract
point id. Following the Perspective pattern, the view takes one parameter
holding the UDT instance path and reads members relative to it. Faceplates are
monitoring only for now: a contract that writes is refused.

A preview here is data, not a Perspective render. Perspective view export is
blocked until a generated view has been imported into an 8.3.6 sandbox.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dcstudio.equipment import EquipmentDefinition
from dcstudio.ignition import IgnitionNode
from dcstudio.sites import find_member
from dcstudio.validation import BLOCKING, ERROR, WARNING, Issue

PERSPECTIVE_EXPORT_STATUS = {
    "status": "blocked",
    "reason": "No generated Perspective view has been imported into an Ignition 8.3.6 sandbox.",
}


@dataclass(frozen=True)
class FaceplateContract:
    id: str
    version: str
    equipment_type: str
    approval_status: str
    path_parameter: str
    reads: tuple[str, ...]
    writes: tuple[str, ...]


def faceplate_from_dict(value: dict[str, Any], source: str = "faceplate") -> FaceplateContract:
    required = ["schemaVersion", "id", "version", "equipmentType", "approvalStatus", "pathParameter", "reads"]
    missing = [key for key in required if key not in value]
    if missing:
        raise ValueError(f"{source} is missing {', '.join(missing)}.")
    return FaceplateContract(
        id=str(value["id"]),
        version=str(value["version"]),
        equipment_type=str(value["equipmentType"]),
        approval_status=str(value["approvalStatus"]),
        path_parameter=str(value["pathParameter"]),
        reads=tuple(str(item) for item in value["reads"]),
        writes=tuple(str(item) for item in value.get("writes", [])),
    )


def load_faceplates(directory: Path) -> dict[str, FaceplateContract]:
    found: dict[str, FaceplateContract] = {}
    if not directory.is_dir():
        return found
    for path in sorted(directory.glob("*.json")):
        contract = faceplate_from_dict(json.loads(path.read_text(encoding="utf-8")), source=str(path))
        if contract.id in found:
            raise ValueError(f"Duplicate faceplate id {contract.id}.")
        found[contract.id] = contract
    return found


def check_faceplate(contract: FaceplateContract, definition: EquipmentDefinition, udt: IgnitionNode | None = None) -> list[Issue]:
    where = f"faceplate/{contract.id}"
    issues: list[Issue] = []
    if contract.writes:
        issues.append(
            Issue(BLOCKING, "faceplate-writes", "Faceplates are monitoring only. Writes are refused: " + ", ".join(contract.writes) + ".", where)
        )
    if contract.equipment_type != definition.equipment_type:
        issues.append(
            Issue(ERROR, "faceplate-type", f"Faceplate is for {contract.equipment_type}. {definition.id} is {definition.equipment_type}.", where)
        )
    if definition.faceplate_ref and definition.faceplate_ref != contract.id:
        issues.append(Issue(WARNING, "faceplate-ref", f"{definition.id} names {definition.faceplate_ref}, not {contract.id}.", where))
    if not contract.path_parameter.strip():
        issues.append(Issue(ERROR, "faceplate-param", "The view needs one parameter that holds the UDT instance path.", where))
    for point_id in contract.reads:
        point = definition.point(point_id)
        if point is None:
            issues.append(Issue(ERROR, "faceplate-point", f"Point {point_id} is not on {definition.id}.", where))
            continue
        if udt is not None and find_member(udt, point.name) is None:
            issues.append(Issue(ERROR, "faceplate-member", f"Point {point_id} reads member {point.name}, which {udt.name} does not have.", where))
    return issues


def preview(contract: FaceplateContract, definition: EquipmentDefinition, snapshot: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for point_id in contract.reads:
        point = definition.point(point_id)
        if point is None:
            continue
        reading = snapshot["points"].get(point_id, {"value": None, "quality": "Bad_NotConnected"})
        rows.append({"pointId": point_id, "label": point.name, "unit": point.unit, "value": reading["value"], "quality": reading["quality"]})
    return {
        "faceplateId": contract.id,
        "equipmentState": snapshot["state"],
        "rows": rows,
        "render": "data preview only, not a Perspective render",
        "perspectiveExport": dict(PERSPECTIVE_EXPORT_STATUS),
    }
