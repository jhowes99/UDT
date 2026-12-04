"""Editable UDT workspace.

The editor and the CLI share this model. Every edit changes the Ignition tag
tree, and export is derived from that tree. Nothing here contacts a gateway.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from dcstudio.equipment import EquipmentDefinition
from dcstudio.ignition import (
    IgnitionNode,
    effective_node,
    export_node,
    index_types,
    inheritance_cycles,
    load_document,
    members_of,
    missing_type_refs,
    parameter_keys,
    parse_document,
)
from dcstudio.match import match_type
from dcstudio.validation import Issue, summary as issue_summary, validate_types


EDITABLE_MEMBER_FIELDS = {
    "readOnly",
    "dataType",
    "valueSource",
    "opcItemPath",
    "expression",
    "value",
    "engUnit",
    "documentation",
    "tooltip",
}
DATA_TYPES = {
    "Boolean",
    "Int1",
    "Int2",
    "Int4",
    "Int8",
    "Float4",
    "Float8",
    "String",
    "DateTime",
    "DataSet",
    "Document",
    "Int1Array",
    "Int2Array",
    "Int4Array",
    "Int8Array",
    "Float4Array",
    "Float8Array",
    "BooleanArray",
    "StringArray",
    "DateTimeArray",
    "ByteArray",
}
VALUE_SOURCES = {"memory", "opc", "expr", "reference", "derived", "db"}
MAX_UNDO = 100


class EditError(ValueError):
    pass


class Workspace:
    def __init__(self, source: Path, save_path: Path, definitions: list[EquipmentDefinition]):
        self.source = source
        self.save_path = save_path
        self.definitions = definitions
        start = save_path if save_path.exists() else source
        self.root = load_document(start)
        self.loaded_from = start
        self.history: list[IgnitionNode] = []
        self.redo_stack: list[IgnitionNode] = []
        self.dirty = False

    def types(self) -> dict[str, IgnitionNode]:
        return index_types(self.root)

    def issues(self, types: dict[str, IgnitionNode]) -> list[Issue]:
        return validate_types(self.root, types, "standard")

    def summary(self) -> dict[str, Any]:
        types = self.types()
        issues = self.issues(types)
        by_type: dict[str, list[Issue]] = {}
        for issue in issues:
            owner = _owner(issue.where, types)
            if owner:
                by_type.setdefault(owner, []).append(issue)
        return {
            "source": str(self.source),
            "loadedFrom": str(self.loaded_from),
            "savePath": str(self.save_path),
            "dirty": self.dirty,
            "canUndo": bool(self.history),
            "canRedo": bool(self.redo_stack),
            "types": [
                {
                    "id": type_id,
                    "parent": node.type_id or None,
                    "memberCount": len(members_of(node)),
                    "issues": issue_summary(by_type.get(type_id, [])),
                }
                for type_id, node in types.items()
            ],
            "validation": issue_summary(issues),
            "inheritanceCycles": inheritance_cycles(types),
            "missingTypeReferences": missing_type_refs(self.root, types),
            "gatewayVerified": False,
        }

    def type_detail(self, type_id: str) -> dict[str, Any]:
        types = self.types()
        node = self._type(types, type_id)
        chain = []
        current = node.type_id
        seen = {type_id}
        while current and current in types and current not in seen:
            chain.append(current)
            seen.add(current)
            current = types[current].type_id
        children = [other for other, item in types.items() if item.type_id == type_id]
        match = match_type(type_id, effective_node(types, type_id), self.definitions).as_dict() if self.definitions else None
        inherited = len(members_of(effective_node(types, type_id))) - len(members_of(node))
        issues = [issue for issue in self.issues(types) if _owner(issue.where, types) == type_id]
        return {
            "id": type_id,
            "parent": node.type_id or None,
            "ancestors": chain,
            "children": children,
            "inheritedMemberCount": max(inherited, 0),
            "effectiveParameters": parameter_keys(effective_node(types, type_id)),
            "parameters": parameter_keys(node),
            "members": [
                {
                    "path": member.path,
                    "tagType": member.tag_type,
                    "dataType": member.data_type,
                    "valueSource": member.value_source,
                    "opcItemPath": member.opc_item_path,
                    "expression": _text(member.props.get("expression")),
                    "value": member.props.get("value"),
                    "engUnit": _text(member.props.get("engUnit")),
                    "typeId": _text(member.props.get("typeId")),
                    "readOnly": member.props.get("readOnly") is True,
                    "writePermissions": bool(member.props.get("writePermissions")),
                }
                for member in members_of(node)
            ],
            "issues": [issue.as_dict() for issue in issues],
            "match": match,
            "native": export_node(node),
        }

    def apply(self, edit: dict[str, Any]) -> None:
        op = edit.get("op")
        handlers = {
            "setParameter": self._set_parameter,
            "removeParameter": self._remove_parameter,
            "addMember": self._add_member,
            "setMember": self._set_member,
            "renameMember": self._rename_member,
            "removeMember": self._remove_member,
            "setParent": self._set_parent,
        }
        if op not in handlers:
            raise EditError(f"Unknown edit {op!r}.")
        before = copy.deepcopy(self.root)
        try:
            handlers[op](edit)
            index_types(self.root)
        except Exception:
            self.root = before
            raise
        self.history.append(before)
        if len(self.history) > MAX_UNDO:
            self.history.pop(0)
        self.redo_stack.clear()
        self.dirty = True

    def undo(self) -> None:
        if not self.history:
            raise EditError("Nothing to undo.")
        self.redo_stack.append(copy.deepcopy(self.root))
        self.root = self.history.pop()
        self.dirty = True

    def redo(self) -> None:
        if not self.redo_stack:
            raise EditError("Nothing to redo.")
        self.history.append(copy.deepcopy(self.root))
        self.root = self.redo_stack.pop()
        self.dirty = True

    def import_document(self, document: Any, mode: str, name: str) -> dict[str, Any]:
        """Replace the workspace with a tag export, or merge its UDTs in.

        Merge never overwrites. A UDT whose id already exists is skipped and
        listed. Either way the import is one undo step.
        """

        if mode not in {"replace", "merge"}:
            raise EditError("Import mode must be replace or merge.")
        try:
            incoming = parse_document(document)
            incoming_types = index_types(incoming)
        except ValueError as exc:
            raise EditError(f"{name} is not an Ignition tag export: {exc}") from exc
        if not incoming_types:
            raise EditError(f"{name} has no UDT definitions.")
        before = copy.deepcopy(self.root)
        if mode == "replace":
            self.root = incoming
            added, skipped = list(incoming_types), []
        else:
            existing = self.types()
            target = _types_folder(self.root)
            added, skipped = [], []
            for type_id, node in incoming_types.items():
                if type_id in existing:
                    skipped.append(type_id)
                    continue
                folder = _folder(target, "/".join(type_id.split("/")[:-1]), create=True)
                folder.children.append(copy.deepcopy(node))
                added.append(type_id)
            try:
                index_types(self.root)
            except ValueError as exc:
                self.root = before
                raise EditError(str(exc)) from exc
        self.history.append(before)
        if len(self.history) > MAX_UNDO:
            self.history.pop(0)
        self.redo_stack.clear()
        self.dirty = True
        self.loaded_from = f"{name} ({'replaced' if mode == 'replace' else 'merged'})"
        return {"mode": mode, "added": added, "skipped": skipped}

    def export(self) -> dict[str, Any]:
        types = self.types()
        cycles = inheritance_cycles(types)
        if cycles:
            raise EditError("Inheritance cycle blocks export: " + "; ".join(cycles))
        return export_node(self.root)

    def save(self) -> Path:
        document = self.export()
        self.save_path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.save_path.with_suffix(self.save_path.suffix + ".tmp")
        temp.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        temp.replace(self.save_path)
        self.dirty = False
        self.loaded_from = self.save_path
        return self.save_path

    def _type(self, types: dict[str, IgnitionNode], type_id: Any) -> IgnitionNode:
        if not isinstance(type_id, str) or type_id not in types:
            raise EditError(f"Unknown UDT type {type_id!r}.")
        return types[type_id]

    def _set_parameter(self, edit: dict[str, Any]) -> None:
        node = self._type(self.types(), edit.get("typeId"))
        key = _name(edit.get("key"), "Parameter name")
        data_type = edit.get("dataType") or "String"
        if data_type not in DATA_TYPES:
            raise EditError(f"Unsupported parameter data type {data_type!r}.")
        parameters = dict(parameter_keys(node))
        entry = dict(parameters.get(key) or {})
        entry["dataType"] = data_type
        if "value" in edit:
            if edit["value"] is None or edit["value"] == "":
                entry.pop("value", None)
            else:
                entry["value"] = edit["value"]
        parameters[key] = entry
        node.props["parameters"] = parameters

    def _remove_parameter(self, edit: dict[str, Any]) -> None:
        node = self._type(self.types(), edit.get("typeId"))
        key = edit.get("key")
        parameters = dict(parameter_keys(node))
        if key not in parameters:
            raise EditError(f"Parameter {key!r} is not on this type.")
        del parameters[key]
        node.props["parameters"] = parameters

    def _add_member(self, edit: dict[str, Any]) -> None:
        node = self._type(self.types(), edit.get("typeId"))
        folder = _folder(node, str(edit.get("folder") or ""), create=True)
        name = _name(edit.get("name"), "Member name")
        if any(child.name == name for child in folder.children):
            raise EditError(f"{name} already exists in this folder.")
        data_type = edit.get("dataType") or "Float4"
        value_source = edit.get("valueSource") or "memory"
        if data_type not in DATA_TYPES:
            raise EditError(f"Unsupported data type {data_type!r}.")
        if value_source not in VALUE_SOURCES:
            raise EditError(f"Unsupported value source {value_source!r}.")
        props: dict[str, Any] = {"valueSource": value_source, "dataType": data_type}
        for key in ("opcItemPath", "engUnit", "documentation"):
            value = edit.get(key)
            if value not in (None, ""):
                if not isinstance(value, str):
                    raise EditError(f"{key} must be text.")
                props[key] = value
        folder.children.append(IgnitionNode(name=name, tag_type="AtomicTag", props=props))

    def _set_member(self, edit: dict[str, Any]) -> None:
        node = self._type(self.types(), edit.get("typeId"))
        member = _member(node, edit.get("path"))
        field = edit.get("field")
        if field not in EDITABLE_MEMBER_FIELDS:
            raise EditError(f"Field {field!r} is not editable here.")
        if member.tag_type != "AtomicTag":
            raise EditError("Only atomic tags have editable fields. Edit the referenced UDT instead.")
        value = edit.get("value")
        if field == "dataType" and value not in DATA_TYPES:
            raise EditError(f"Unsupported data type {value!r}.")
        if field == "valueSource" and value not in VALUE_SOURCES:
            raise EditError(f"Unsupported value source {value!r}.")
        if field == "readOnly":
            if not isinstance(value, bool):
                raise EditError("readOnly must be true or false.")
            value = value or None
        if value is None or value == "":
            member.props.pop(field, None)
        else:
            member.props[field] = value

    def _rename_member(self, edit: dict[str, Any]) -> None:
        node = self._type(self.types(), edit.get("typeId"))
        path = str(edit.get("path") or "")
        member = _member(node, path)
        parent = _folder(node, "/".join(path.split("/")[:-1]), create=False)
        name = _name(edit.get("name"), "Member name")
        if any(child.name == name and child is not member for child in parent.children):
            raise EditError(f"{name} already exists in this folder.")
        member.name = name

    def _remove_member(self, edit: dict[str, Any]) -> None:
        node = self._type(self.types(), edit.get("typeId"))
        path = str(edit.get("path") or "")
        member = _member(node, path)
        parent = _folder(node, "/".join(path.split("/")[:-1]), create=False)
        parent.children = [child for child in parent.children if child is not member]

    def _set_parent(self, edit: dict[str, Any]) -> None:
        types = self.types()
        node = self._type(types, edit.get("typeId"))
        parent = edit.get("parent") or ""
        if parent and parent not in types:
            raise EditError(f"Parent {parent!r} is not a UDT in this document.")
        previous = node.props.get("typeId", "")
        node.props["typeId"] = parent
        cycles = inheritance_cycles(self.types())
        if cycles:
            node.props["typeId"] = previous
            raise EditError("That parent would create an inheritance cycle: " + "; ".join(cycles))


def _owner(where: str, types: dict[str, IgnitionNode]) -> str | None:
    """The type an issue location belongs to: the longest type id that prefixes it."""
    best = None
    for type_id in types:
        if (where == type_id or where.startswith(type_id + "/")) and (best is None or len(type_id) > len(best)):
            best = type_id
    return best


def _types_folder(root: IgnitionNode) -> IgnitionNode:
    if root.name == "_types_":
        return root
    found = next((child for child in root.children if child.name == "_types_" and child.tag_type == "Folder"), None)
    if found is None:
        found = IgnitionNode(name="_types_", tag_type="Folder")
        root.children.append(found)
    return found


def _folder(node: IgnitionNode, path: str, create: bool) -> IgnitionNode:
    current = node
    for part in [item for item in path.split("/") if item]:
        match = next((child for child in current.children if child.name == part), None)
        if match is None:
            if not create:
                raise EditError(f"Folder {path!r} does not exist.")
            match = IgnitionNode(name=_name(part, "Folder name"), tag_type="Folder")
            current.children.append(match)
        elif match.tag_type != "Folder":
            raise EditError(f"{part} is a {match.tag_type}, not a folder.")
        current = match
    return current


def _member(node: IgnitionNode, path: Any) -> IgnitionNode:
    if not isinstance(path, str) or not path:
        raise EditError("Member path is required.")
    parts = path.split("/")
    folder = _folder(node, "/".join(parts[:-1]), create=False)
    match = next((child for child in folder.children if child.name == parts[-1]), None)
    if match is None:
        raise EditError(f"Member {path!r} does not exist.")
    return match


def _name(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EditError(f"{label} is required.")
    text = value.strip()
    if "/" in text or text.startswith("_") and text.endswith("_"):
        raise EditError(f"{label} {text!r} is not allowed.")
    return text


def _text(value: Any) -> str | None:
    return None if value is None else str(value)
