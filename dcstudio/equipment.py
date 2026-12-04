"""Approved equipment contracts.

A contract is the studio's model. It is not an Ignition tag document.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PointContract:
    id: str
    name: str
    data_type: str
    unit: str
    access: str
    required: bool
    mapping_required: bool


@dataclass(frozen=True)
class ApprovedMapping:
    point_id: str
    opc_item_path: str
    verified: bool
    provenance: str = ""


@dataclass
class EquipmentDefinition:
    id: str
    version: str
    name: str
    family: str
    equipment_type: str
    approval_status: str
    schema_version: str
    parameters: dict[str, Any]
    points: list[PointContract]
    approved_mappings: list[ApprovedMapping] = field(default_factory=list)
    approved_extension_names: list[str] = field(default_factory=list)
    parent_id: str | None = None
    faceplate_ref: str | None = None
    description: str = ""

    def required_parameters(self) -> list[str]:
        return [key for key, spec in self.parameters.items() if isinstance(spec, dict) and spec.get("required")]

    def point(self, point_id: str) -> PointContract | None:
        return next((point for point in self.points if point.id == point_id), None)

    def point_by_name(self, name: str) -> PointContract | None:
        matches = [point for point in self.points if point.name == name]
        if len(matches) > 1:
            raise ValueError(f"{self.id} has more than one point named {name}.")
        return matches[0] if matches else None

    def mapping_for(self, point_id: str, opc_item_path: str | None) -> ApprovedMapping | None:
        if opc_item_path is None:
            return None
        for mapping in self.approved_mappings:
            if mapping.point_id == point_id and mapping.opc_item_path == opc_item_path:
                return mapping
        return None


def load_library(directory: Path, recursive: bool = False) -> list[EquipmentDefinition]:
    definitions: list[EquipmentDefinition] = []
    paths = sorted(directory.rglob("*.json") if recursive else directory.glob("*.json"))
    seen: set[str] = set()
    for path in paths:
        definition = definition_from_dict(json.loads(path.read_text(encoding="utf-8")), source=str(path))
        if definition.id in seen:
            raise ValueError(f"Duplicate equipment id {definition.id}.")
        seen.add(definition.id)
        definitions.append(definition)
    _reject_parent_cycles(definitions)
    return definitions


def definition_from_dict(value: dict[str, Any], source: str = "definition") -> EquipmentDefinition:
    required = [
        "schemaVersion",
        "id",
        "version",
        "name",
        "family",
        "equipmentType",
        "approvalStatus",
        "parameters",
        "points",
    ]
    missing = [key for key in required if key not in value]
    if missing:
        raise ValueError(f"{source} is missing {', '.join(missing)}.")
    if not str(value["id"]).strip():
        raise ValueError(f"{source} needs a stable id.")
    points = [_point(item, source) for item in value["points"]]
    point_ids = [point.id for point in points]
    if len(point_ids) != len(set(point_ids)):
        raise ValueError(f"{source} repeats a point id.")
    mappings = [
        ApprovedMapping(
            point_id=str(item["pointId"]),
            opc_item_path=str(item["opcItemPath"]),
            verified=bool(item.get("verified", False)),
            provenance=str(item.get("provenance", "")),
        )
        for item in value.get("approvedMappings", [])
    ]
    known_ids = set(point_ids)
    for mapping in mappings:
        if mapping.point_id not in known_ids:
            raise ValueError(f"{source} mapping {mapping.point_id} does not match a point.")
    return EquipmentDefinition(
        id=str(value["id"]),
        version=str(value["version"]),
        name=str(value["name"]),
        family=str(value["family"]),
        equipment_type=str(value["equipmentType"]),
        approval_status=str(value["approvalStatus"]),
        schema_version=str(value["schemaVersion"]),
        parameters=dict(value["parameters"]),
        points=points,
        approved_mappings=mappings,
        approved_extension_names=[str(name) for name in value.get("approvedExtensionNames", [])],
        parent_id=str(value["parentId"]) if value.get("parentId") else None,
        faceplate_ref=str(value["faceplateRef"]) if value.get("faceplateRef") else None,
        description=str(value.get("description") or ""),
    )


def _point(value: dict[str, Any], source: str) -> PointContract:
    required = ["id", "name", "dataType", "unit", "access", "required", "mappingRequired"]
    missing = [key for key in required if key not in value]
    if missing:
        raise ValueError(f"{source} point is missing {', '.join(missing)}.")
    return PointContract(
        id=str(value["id"]),
        name=str(value["name"]),
        data_type=str(value["dataType"]),
        unit=str(value["unit"]),
        access=str(value["access"]),
        required=bool(value["required"]),
        mapping_required=bool(value["mappingRequired"]),
    )


def _reject_parent_cycles(definitions: list[EquipmentDefinition]) -> None:
    by_id = {item.id: item for item in definitions}
    for start in by_id:
        seen: list[str] = []
        current: str | None = start
        while current:
            if current in seen:
                raise ValueError(f"Equipment inheritance cycle: {' -> '.join(seen + [current])}.")
            seen.append(current)
            parent = by_id[current].parent_id if current in by_id else None
            if parent and parent not in by_id:
                break
            current = parent
