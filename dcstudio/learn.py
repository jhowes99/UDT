"""Live examples for the Learn page, taken from the real library. Nothing here changes the workspace."""

from __future__ import annotations

import copy
from typing import Any

from dcstudio.ignition import IgnitionNode, export_node, index_types
from dcstudio.standards import StandardsError, apply as apply_standard


def _tags_with(node: dict[str, Any], prefix: str = "") -> list[tuple[str, dict[str, Any]]]:
    """(member path, tag JSON without children) for every tag that has alarms or history."""

    found = []
    for tag in node.get("tags") or []:
        path = prefix + tag.get("name", "")
        if tag.get("alarms") or tag.get("historyEnabled"):
            found.append((path, {k: v for k, v in tag.items() if k != "tags"}))
        found.extend(_tags_with(tag, path + "/"))
    return found


def standard_preview(root: IgnitionNode, type_id: str, standards: dict[str, Any] | None, limit: int = 8) -> dict[str, Any]:
    """What "Add standard alarms & history" would write into one UDT, worked out on a copy.

    Alarmed members come first, so a lesson can show both a fixed setpoint and one taken from a parameter.
    """

    if not standards or type_id not in (standards.get("types") or {}):
        raise StandardsError(f"No standard is written for {type_id}.")
    working = copy.deepcopy(root)
    types = index_types(working)
    if type_id not in types:
        raise StandardsError(f"No UDT {type_id} is open in the studio.")
    result = apply_standard(types, type_id, standards)
    native = export_node(types[type_id])
    tagged = _tags_with(native)
    tagged.sort(key=lambda item: (not item[1].get("alarms"), item[0]))
    return {
        "type": type_id,
        "standard": standards["types"][type_id],
        "history": standards.get("history") or {},
        "status": standards.get("status"),
        "note": standards.get("note"),
        "result": result,
        "parameters": {key: value for key, value in (native.get("parameters") or {}).items() if key in result["parameters"]},
        "members": [{"path": path, "native": tag} for path, tag in tagged[:limit]],
        "memberCount": len(tagged),
    }
