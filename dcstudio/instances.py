"""Ignition tag JSON for site equipment.

Each piece of equipment becomes a UdtInstance in its folder. Following the
export rule, a parameter is written only when a layer above the UDT default
set it, and an override is written as a member node holding only the changed
property. This output has not been imported into an 8.3.6 gateway.
"""

from __future__ import annotations

from typing import Any

from dcstudio.sites import ResolvedEquipment, SitePlan


def instance_node(item: ResolvedEquipment) -> dict[str, Any]:
    node: dict[str, Any] = {"name": item.id, "tagType": "UdtInstance", "typeId": item.type_id}
    parameters = {
        name: ({"dataType": value.data_type, "value": value.value} if value.data_type else {"value": value.value})
        for name, value in item.parameters.items()
        if value.source != "udt"
    }
    if parameters:
        node["parameters"] = parameters
    tags: list[dict[str, Any]] = []
    for override in item.overrides:
        _place_override(tags, str(override["member"]).split("/"), str(override["property"]), override["value"])
    if tags:
        node["tags"] = tags
    return node


def _place_override(tags: list[dict[str, Any]], parts: list[str], prop: str, value: Any) -> None:
    name = parts[0]
    leaf = len(parts) == 1
    existing = next((tag for tag in tags if tag["name"] == name), None)
    if existing is None:
        existing = {"name": name, "tagType": "AtomicTag" if leaf else "Folder"}
        tags.append(existing)
    if leaf:
        existing[prop] = value
    else:
        _place_override(existing.setdefault("tags", []), parts[1:], prop, value)


def instance_document(plan: SitePlan) -> dict[str, Any]:
    root: dict[str, Any] = {"name": "", "tagType": "Folder", "tags": []}
    for item in sorted(plan.equipment, key=lambda equipment: (equipment.folder, equipment.id)):
        parent = root
        for part in [segment for segment in item.folder.split("/") if segment]:
            folder = next((tag for tag in parent["tags"] if tag["name"] == part and tag["tagType"] == "Folder"), None)
            if folder is None:
                folder = {"name": part, "tagType": "Folder", "tags": []}
                parent["tags"].append(folder)
            parent = folder
        parent["tags"].append(instance_node(item))
    return {"tags": root["tags"]}
