"""Read and write Ignition tag-configuration JSON.

The shape follows the tag documents this project already generates
(`tagType` of Folder, UdtType, UdtInstance, AtomicTag). It has not been
imported back into an Ignition 8.3.6 gateway from this repository. A passing
round-trip here preserves the document. It does not prove gateway behavior.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator


@dataclass
class IgnitionNode:
    name: str
    tag_type: str
    props: dict[str, Any] = field(default_factory=dict)
    children: list["IgnitionNode"] = field(default_factory=list)

    @property
    def type_id(self) -> str:
        value = self.props.get("typeId") or ""
        return str(value)


@dataclass
class Member:
    path: str
    tag_type: str
    data_type: str | None
    value_source: str | None
    opc_item_path: str | None
    props: dict[str, Any]


def parse_node(value: Any) -> IgnitionNode:
    if not isinstance(value, dict):
        raise ValueError("Ignition tag node must be an object.")
    if "name" not in value or "tagType" not in value:
        raise ValueError("Ignition tag node needs name and tagType.")
    raw_children = value.get("tags", [])
    if raw_children is None:
        raw_children = []
    if not isinstance(raw_children, list):
        raise ValueError(f"tags on {value.get('name')!r} must be a list.")
    props = {key: item for key, item in value.items() if key not in {"name", "tagType", "tags"}}
    return IgnitionNode(
        name=str(value["name"]),
        tag_type=str(value["tagType"]),
        props=props,
        children=[parse_node(child) for child in raw_children],
    )


def load_document(path: Path) -> IgnitionNode:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return IgnitionNode(name="", tag_type="Folder", children=[parse_node(item) for item in data])
    if isinstance(data, dict) and "tagType" not in data and "tags" in data:
        props = {key: item for key, item in data.items() if key != "tags"}
        name = str(props.pop("name", ""))
        return IgnitionNode(
            name=name,
            tag_type="Folder",
            props=props,
            children=[parse_node(item) for item in data["tags"]],
        )
    return parse_node(data)


def export_node(node: IgnitionNode) -> dict[str, Any]:
    exported: dict[str, Any] = {"name": node.name, "tagType": node.tag_type}
    exported.update(node.props)
    if node.children:
        exported["tags"] = [export_node(child) for child in node.children]
    return exported


def semantic_equal(left: IgnitionNode, right: IgnitionNode) -> bool:
    return left.name == right.name and left.tag_type == right.tag_type and left.props == right.props and len(left.children) == len(right.children) and all(
        semantic_equal(a, b) for a, b in zip(left.children, right.children)
    )


def index_types(root: IgnitionNode) -> dict[str, IgnitionNode]:
    """Map Ignition type ids such as UPS/Base/UPS_Base to their UdtType node.

    The synthetic root folder `_types_` is omitted from the id, matching the
    typeId values already written by the UDT generator.
    """

    found: dict[str, IgnitionNode] = {}

    def walk(node: IgnitionNode, folders: list[str], skip_root_name: bool) -> None:
        if node.tag_type == "Folder":
            next_folders = folders
            if not (skip_root_name and node.name == "_types_"):
                next_folders = folders + [node.name]
            for child in node.children:
                walk(child, next_folders, False)
            return
        if node.tag_type == "UdtType":
            type_id = "/".join([*folders, node.name]) if folders else node.name
            if type_id in found:
                raise ValueError(f"Duplicate UDT type id {type_id}.")
            found[type_id] = node
            for child in node.children:
                if child.tag_type == "Folder":
                    walk(child, [*folders, node.name], False)
            return

    walk(root, [], True)
    return found


def inheritance_cycles(types: dict[str, IgnitionNode]) -> list[str]:
    cycles: list[str] = []
    reported: set[frozenset[str]] = set()
    for start in types:
        seen: list[str] = []
        current: str | None = start
        while current:
            if current in seen:
                loop = seen[seen.index(current) :] + [current]
                key = frozenset(loop)
                if key not in reported:
                    reported.add(key)
                    cycles.append(" -> ".join(loop))
                break
            seen.append(current)
            parent = types[current].type_id if current in types else ""
            if not parent or parent not in types:
                break
            current = parent
    return cycles


def missing_type_refs(root: IgnitionNode, types: dict[str, IgnitionNode]) -> list[str]:
    missing: list[str] = []

    def walk(node: IgnitionNode) -> None:
        if node.tag_type in {"UdtType", "UdtInstance"} and node.type_id and node.type_id not in types:
            missing.append(node.type_id)
        for child in node.children:
            walk(child)

    walk(root)
    return missing


def members_of(node: IgnitionNode) -> list[Member]:
    """Atomic tags and nested UDT instances that belong to this definition.

    Members inside a nested UdtInstance are not flattened into the parent.
    Their configuration lives on the referenced type.
    """

    found: list[Member] = []

    def walk(current: IgnitionNode, prefix: str) -> None:
        for child in current.children:
            path = f"{prefix}/{child.name}" if prefix else child.name
            if child.tag_type == "AtomicTag":
                found.append(
                    Member(
                        path=path,
                        tag_type=child.tag_type,
                        data_type=_text(child.props.get("dataType")),
                        value_source=_text(child.props.get("valueSource")),
                        opc_item_path=_text(child.props.get("opcItemPath")),
                        props=dict(child.props),
                    )
                )
            elif child.tag_type == "UdtInstance":
                found.append(
                    Member(
                        path=path,
                        tag_type=child.tag_type,
                        data_type=None,
                        value_source="udtInstance",
                        opc_item_path=None,
                        props={"typeId": child.type_id},
                    )
                )
            elif child.tag_type == "Folder":
                walk(child, path)

    walk(node, "")
    return found


def parameter_keys(node: IgnitionNode) -> dict[str, Any]:
    raw = node.props.get("parameters") or {}
    if not isinstance(raw, dict):
        raise ValueError(f"parameters on {node.name!r} must be an object.")
    return raw


def iter_type_ids(types: dict[str, IgnitionNode]) -> Iterator[str]:
    return iter(types)


def _text(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)
