"""Read and write Ignition tag-configuration JSON.

The shape follows the tag documents this project already generates
(`tagType` of Folder, UdtType, UdtInstance, AtomicTag). It has not been
imported back into an Ignition 8.3.6 gateway from this repository. A passing
round-trip here preserves the document. It does not prove gateway behavior.
"""

from __future__ import annotations

import copy
import json
import re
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


PARAMETER_TEXT = re.compile(r"(?<!\{)\{[A-Za-z_][A-Za-z0-9_]*(?:[+\-][0-9]+)?(?:\|[^{}]*)?\}(?!\})")
BOUND_PROPERTIES = ("opcItemPath", "sourceTagPath", "opcServer")
DEFAULT_DATA_TYPE = "Int4"
DEFAULT_VALUE_SOURCE = "memory"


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
    return parse_document(json.loads(path.read_text(encoding="utf-8")))


def parse_document(data: Any) -> IgnitionNode:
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
        if node.tag_type == "Folder" or (skip_root_name and node.tag_type == "Provider"):
            next_folders = folders
            if not (skip_root_name and (node.name in {"", "_types_"} or node.tag_type == "Provider")):
                next_folders = folders + [node.name]
            for child in node.children:
                walk(child, next_folders, skip_root_name and (node.name == "" or node.tag_type == "Provider"))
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

    An Ignition export leaves out properties that are still at their default,
    so a missing dataType is Int4 and a missing valueSource is memory.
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
                        data_type=_text(child.props.get("dataType", DEFAULT_DATA_TYPE)),
                        value_source=_text(child.props.get("valueSource", DEFAULT_VALUE_SOURCE)),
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


def ancestors(types: dict[str, IgnitionNode], type_id: str) -> list[str]:
    """Parent chain nearest first. Stops at a missing parent or a loop."""

    chain: list[str] = []
    seen = {type_id}
    current = types[type_id].type_id if type_id in types else ""
    while current and current in types and current not in seen:
        chain.append(current)
        seen.add(current)
        current = types[current].type_id
    return chain


def effective_node(types: dict[str, IgnitionNode], type_id: str) -> IgnitionNode:
    """The type as an instance sees it: inherited members and parameters merged.

    A member on the child replaces the same-named property on the parent.
    Folders merge by name.
    """

    chain = [type_id, *ancestors(types, type_id)]
    merged = copy.deepcopy(types[chain[-1]])
    for current in reversed(chain[:-1]):
        merged = _merge(merged, types[current])
    merged.name = types[type_id].name
    merged.props["typeId"] = types[type_id].props.get("typeId", "")
    return merged


def needed_types(types: dict[str, IgnitionNode], type_ids: list[str]) -> list[str]:
    """Types a package must carry for these ids: parents and nested instance types."""

    found: list[str] = []
    pending = list(type_ids)
    while pending:
        current = pending.pop(0)
        if current in found or current not in types:
            continue
        found.append(current)
        pending.extend(ancestors(types, current))
        for member in members_of(types[current]):
            nested = member.props.get("typeId") if member.tag_type == "UdtInstance" else None
            if nested:
                pending.append(str(nested))
    return [type_id for type_id in types if type_id in found]


def filter_document(root: IgnitionNode, keep: set[str]) -> IgnitionNode:
    """Copy of the type document holding only the listed type ids and their folders."""

    def walk(node: IgnitionNode, folders: list[str], is_root: bool) -> IgnitionNode | None:
        if node.tag_type == "UdtType":
            type_id = "/".join([*folders, node.name])
            return copy.deepcopy(node) if type_id in keep else None
        if node.tag_type != "Folder":
            return None
        next_folders = folders if (is_root and node.name == "_types_") or (is_root and not node.name) else [*folders, node.name]
        children = [kept for child in node.children if (kept := walk(child, next_folders, False)) is not None]
        if not children and not is_root:
            return None
        return IgnitionNode(name=node.name, tag_type=node.tag_type, props=dict(node.props), children=children)

    result = walk(root, [], True)
    return result if result is not None else IgnitionNode(name=root.name, tag_type="Folder")


def _merge(parent: IgnitionNode, child: IgnitionNode) -> IgnitionNode:
    merged = IgnitionNode(name=child.name, tag_type=child.tag_type, props=dict(parent.props), children=[])
    for key, value in child.props.items():
        if key == "parameters" and isinstance(value, dict):
            params = dict(parent.props.get("parameters") or {})
            for name, spec in value.items():
                base = params.get(name)
                params[name] = {**base, **spec} if isinstance(base, dict) and isinstance(spec, dict) else spec
            merged.props["parameters"] = params
        else:
            merged.props[key] = value
    by_name = {item.name: item for item in parent.children}
    order = [item.name for item in parent.children]
    for item in child.children:
        if item.name in by_name and by_name[item.name].tag_type == item.tag_type:
            by_name[item.name] = _merge(by_name[item.name], item)
        else:
            if item.name not in by_name:
                order.append(item.name)
            by_name[item.name] = copy.deepcopy(item)
    merged.children = [copy.deepcopy(by_name[name]) for name in order]
    return merged


def _text(value: Any) -> str | None:
    if value is None:
        return None
    return str(binding_text(value))


def binding_text(value: Any) -> Any:
    """The text of a parameter binding, or the value unchanged."""
    if isinstance(value, dict) and value.get("bindType") == "parameter" and isinstance(value.get("binding"), str):
        return value["binding"]
    return value


def bind_parameters(value: Any) -> Any:
    """Text with a {Parameter} becomes a parameter binding.

    A UDT member property only substitutes parameters through a binding. Plain
    text is kept literally, so the sandbox reads Bad_NodeIdUnknown for
    ns=1;s=[{DeviceName}]... written as plain text.
    """
    if isinstance(value, str) and PARAMETER_TEXT.search(value.replace("{{", "").replace("}}", "")):
        return {"bindType": "parameter", "binding": value}
    return value
