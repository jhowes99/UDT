"""Local engineering graphs.

A graph is a JSON document on disk. A baseline graph is never edited in place.
Clone it first. The bundled schema is generic and is not an approved customer
or Meta schema. Cycles are allowed unless the schema prohibits that
relationship type.
"""

from __future__ import annotations

import csv
import io
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

FORMAT = "dcstudio-graph/1"
HISTORY_LIMIT = 30

GENERIC_SCHEMA: dict[str, Any] = {
    "id": "generic.local/1",
    "version": "1",
    "generic": True,
    "label": "Generic local schema for testing. Not an approved customer schema and not a Meta schema.",
    "nodeTypes": {
        "site": {"required": ["name"], "properties": {"name": "string", "siteId": "string"}},
        "equipment": {
            "required": ["name"],
            "properties": {
                "name": "string",
                "udtType": "string",
                "instanceName": "string",
                "tagPath": "string",
                "faceplate": "string",
                "equipmentId": "string",
            },
        },
        "device": {"required": ["name"], "properties": {"name": "string", "protocol": "string"}},
    },
    "relationships": {
        "contains": {"from": ["site", "equipment"], "to": ["equipment", "device"], "directed": True, "cardinality": "many"},
        "connects": {"from": ["device", "equipment"], "to": ["equipment", "device"], "directed": True, "cardinality": "many"},
    },
    "prohibitedCycles": [],
}

TEMPLATES: dict[str, dict[str, Any]] = {
    "generic.site-equipment": {
        "id": "generic.site-equipment",
        "generic": True,
        "synthetic": True,
        "label": "Synthetic example. A site contains one equipment node. Not a real site and not approved topology.",
        "nodes": [
            {"key": "site", "type": "site", "properties": {"name": "Site"}},
            {"key": "equipment", "type": "equipment", "properties": {"name": "Equipment"}},
        ],
        "relationships": [{"key": "link", "type": "contains", "source": "site", "target": "equipment"}],
    }
}


class GraphError(ValueError):
    pass


def _safe_id(value: str) -> str:
    text = str(value or "").strip()
    if not text or any(char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-" for char in text):
        raise GraphError("Use an id made of letters, numbers, dots, underscores, or hyphens.")
    return text


def blank(graph_id: str, role: str = "candidate") -> dict[str, Any]:
    if role not in {"candidate", "baseline"}:
        raise GraphError("Role must be candidate or baseline.")
    return {
        "format": FORMAT,
        "id": _safe_id(graph_id),
        "version": 1,
        "role": role,
        "schema": deepcopy(GENERIC_SCHEMA),
        "nodes": [],
        "relationships": [],
        "provenance": {"source": "local", "generic": True, "clonedFrom": None},
    }


def _node(graph: dict[str, Any], node_id: str) -> dict[str, Any]:
    found = next((node for node in graph["nodes"] if node["id"] == node_id), None)
    if found is None:
        raise GraphError(f"No node {node_id}.")
    return found


def _relationship(graph: dict[str, Any], relationship_id: str) -> dict[str, Any]:
    found = next((item for item in graph["relationships"] if item["id"] == relationship_id), None)
    if found is None:
        raise GraphError(f"No relationship {relationship_id}.")
    return found


def apply_op(graph: dict[str, Any], op: dict[str, Any]) -> dict[str, Any]:
    """Return a new graph with one edit applied. The input graph is not changed."""

    if not isinstance(op, dict) or not op.get("op"):
        raise GraphError("Send an operation with an op name.")
    updated = deepcopy(graph)
    kind = op["op"]
    if kind == "add-node":
        node_id = _safe_id(str(op.get("id") or ""))
        if any(node["id"] == node_id for node in updated["nodes"]):
            raise GraphError(f"Node {node_id} already exists.")
        node_type = str(op.get("type") or "")
        if node_type not in updated["schema"]["nodeTypes"]:
            raise GraphError(f"{node_type or 'missing type'} is not a node type in this schema.")
        updated["nodes"].append({
            "id": node_id,
            "type": node_type,
            "x": float(op.get("x") or 0),
            "y": float(op.get("y") or 0),
            "properties": dict(op.get("properties") or {}),
        })
    elif kind == "update-node":
        node = _node(updated, _safe_id(str(op.get("id") or "")))
        if "properties" in op:
            if not isinstance(op["properties"], dict):
                raise GraphError("Node properties must be an object.")
            node["properties"].update(op["properties"])
        if "x" in op:
            node["x"] = float(op["x"])
        if "y" in op:
            node["y"] = float(op["y"])
    elif kind == "move-node":
        node = _node(updated, _safe_id(str(op.get("id") or "")))
        node["x"] = float(op.get("x") or 0)
        node["y"] = float(op.get("y") or 0)
    elif kind == "layout":
        for node_id, (x, y) in layered_positions(updated).items():
            node = _node(updated, node_id)
            node["x"], node["y"] = x, y
    elif kind == "delete-node":
        node_id = _safe_id(str(op.get("id") or ""))
        _node(updated, node_id)
        updated["nodes"] = [node for node in updated["nodes"] if node["id"] != node_id]
        updated["relationships"] = [item for item in updated["relationships"] if item["source"] != node_id and item["target"] != node_id]
    elif kind == "add-relationship":
        relationship_id = _safe_id(str(op.get("id") or ""))
        if any(item["id"] == relationship_id for item in updated["relationships"]):
            raise GraphError(f"Relationship {relationship_id} already exists.")
        relationship_type = str(op.get("type") or "")
        if relationship_type not in updated["schema"]["relationships"]:
            raise GraphError(f"{relationship_type or 'missing type'} is not a relationship type in this schema.")
        source = _safe_id(str(op.get("source") or ""))
        target = _safe_id(str(op.get("target") or ""))
        _node(updated, source)
        _node(updated, target)
        updated["relationships"].append({
            "id": relationship_id,
            "type": relationship_type,
            "source": source,
            "target": target,
            "properties": dict(op.get("properties") or {}),
        })
    elif kind == "update-relationship":
        item = _relationship(updated, _safe_id(str(op.get("id") or "")))
        if "properties" in op:
            if not isinstance(op["properties"], dict):
                raise GraphError("Relationship properties must be an object.")
            item["properties"].update(op["properties"])
        if op.get("type"):
            if op["type"] not in updated["schema"]["relationships"]:
                raise GraphError(f"{op['type']} is not a relationship type in this schema.")
            item["type"] = op["type"]
    elif kind == "delete-relationship":
        relationship_id = _safe_id(str(op.get("id") or ""))
        _relationship(updated, relationship_id)
        updated["relationships"] = [item for item in updated["relationships"] if item["id"] != relationship_id]
    else:
        raise GraphError(f"Unknown operation {kind}.")
    updated["version"] = int(updated.get("version") or 1) + 1
    return updated


def layered_positions(graph: dict[str, Any], spacing_x: int = 200, spacing_y: int = 120) -> dict[str, tuple[float, float]]:
    """Tiers by link depth: sources on top, what they feed below. Unlinked nodes go last."""

    ids = [node["id"] for node in graph.get("nodes") or []]
    known = set(ids)
    children: dict[str, list[str]] = {node_id: [] for node_id in ids}
    parents: dict[str, list[str]] = {node_id: [] for node_id in ids}
    for item in graph.get("relationships") or []:
        if item.get("source") in known and item.get("target") in known and item["source"] != item["target"]:
            children[item["source"]].append(item["target"])
            parents[item["target"]].append(item["source"])
    linked = {node_id for node_id in ids if children[node_id] or parents[node_id]}
    level = {node_id: 0 for node_id in linked}
    for _ in range(len(linked)):
        changed = False
        for node_id in linked:
            for child in children[node_id]:
                if level[child] < level[node_id] + 1 and level[node_id] + 1 < len(linked):
                    level[child] = level[node_id] + 1
                    changed = True
        if not changed:
            break
    rows: dict[int, list[str]] = {}
    for node_id in ids:
        if node_id in linked:
            rows.setdefault(level[node_id], []).append(node_id)
    types = {node["id"]: node.get("type") for node in graph.get("nodes") or []}
    loose_sites = [node_id for node_id in ids if node_id not in linked and types[node_id] == "site"]
    if loose_sites:
        rows = {depth + 1: row for depth, row in rows.items()}
        rows[0] = loose_sites
    loose = [node_id for node_id in ids if node_id not in linked and types[node_id] != "site"]
    if loose:
        rows[(max(rows) + 1) if rows else 0] = loose
    order: dict[str, float] = {}
    positions: dict[str, tuple[float, float]] = {}
    widest = max((len(row) for row in rows.values()), default=1)
    for depth in sorted(rows):
        row = rows[depth]
        row.sort(key=lambda node_id: (min((order[p] for p in parents[node_id] if p in order), default=float("inf")), node_id))
        offset = (widest - len(row)) * spacing_x / 2
        for index, node_id in enumerate(row):
            order[node_id] = index
            positions[node_id] = (40 + offset + index * spacing_x, 40 + depth * spacing_y)
    return positions


def _cycles(graph: dict[str, Any], relationship_type: str) -> list[str]:
    edges: dict[str, list[str]] = {}
    for item in graph["relationships"]:
        if item["type"] == relationship_type:
            edges.setdefault(item["source"], []).append(item["target"])
    found: list[str] = []

    def walk(node_id: str, stack: list[str]) -> None:
        if node_id in stack:
            start = stack.index(node_id)
            found.append(" -> ".join(stack[start:] + [node_id]))
            return
        for nxt in edges.get(node_id, []):
            walk(nxt, stack + [node_id])

    for node in graph["nodes"]:
        walk(node["id"], [])
    return found


def validate(graph: dict[str, Any], known_types: set[str] | None = None) -> list[dict[str, Any]]:
    """Findings for this graph. A cycle is an error only when the schema prohibits that relationship type."""

    schema = graph.get("schema") or GENERIC_SCHEMA
    findings: list[dict[str, Any]] = []

    def add(severity: str, code: str, where: str, description: str, action: str, status: str) -> None:
        findings.append({
            "id": f"graph:{code}:{where}",
            "severity": severity,
            "category": "graph",
            "path": where,
            "description": description,
            "action": action,
            "status": status,
            "inferred": False,
        })

    if schema.get("generic"):
        add("Information", "generic-schema", graph.get("id") or "", schema.get("label") or "This schema is generic.", "Replace it with an approved schema when one is provided. Do not treat this graph as customer topology.", "information")
    node_ids = [node.get("id") for node in graph.get("nodes") or []]
    for node_id in sorted({item for item in node_ids if node_ids.count(item) > 1}):
        add("Error", "duplicate-node", str(node_id), f"Node id {node_id} is used more than once.", "Give one of the nodes a new id.", "failed")
    rel_ids = [item.get("id") for item in graph.get("relationships") or []]
    for rel_id in sorted({item for item in rel_ids if rel_ids.count(item) > 1}):
        add("Error", "duplicate-relationship", str(rel_id), f"Relationship id {rel_id} is used more than once.", "Give one of the relationships a new id.", "failed")
    known_nodes = {node.get("id") for node in graph.get("nodes") or []}
    for node in graph.get("nodes") or []:
        where = str(node.get("id") or "")
        spec = (schema.get("nodeTypes") or {}).get(node.get("type"))
        if spec is None:
            add("Error", "node-type", where, f"Node type {node.get('type')!r} is not in this schema.", "Choose a node type from the schema.", "failed")
            continue
        props = node.get("properties") or {}
        for key in spec.get("required") or []:
            if props.get(key) in (None, ""):
                add("Error", "required-property", f"{where}.{key}", f"{where} is missing required property {key}.", "Fill in the property. The studio will not invent it.", "failed")
        for key, expected in (spec.get("properties") or {}).items():
            if key not in props or props[key] in (None, ""):
                continue
            if not _type_ok(props[key], expected):
                add("Error", "property-type", f"{where}.{key}", f"{where}.{key} should be {expected}.", "Correct the value.", "failed")
        udt_type = props.get("udtType")
        if udt_type:
            if known_types is not None and udt_type not in known_types:
                add("Error", "missing-udt", where, f"{where} names UDT {udt_type}, which is not in the open document.", "Open the UDT document that contains it, or clear the association.", "failed")
        elif node.get("type") == "equipment":
            add("Information", "no-udt", where, f"{where} has no explicit UDT association.", "Set udtType yourself if this node should generate an instance. A name is not an association.", "unknown")
    for item in graph.get("relationships") or []:
        where = str(item.get("id") or "")
        spec = (schema.get("relationships") or {}).get(item.get("type"))
        if spec is None:
            add("Error", "relationship-type", where, f"Relationship type {item.get('type')!r} is not in this schema.", "Choose a relationship type from the schema.", "failed")
            continue
        if item.get("source") not in known_nodes or item.get("target") not in known_nodes:
            add("Error", "missing-endpoint", where, f"{where} points at a node that is not in this graph.", "Fix the source and target, or delete the relationship.", "failed")
            continue
        source = next(node for node in graph["nodes"] if node["id"] == item["source"])
        target = next(node for node in graph["nodes"] if node["id"] == item["target"])
        if source.get("type") not in (spec.get("from") or []):
            add("Error", "relationship-source", where, f"{where} cannot start at a {source.get('type')} node.", "Use a source type this relationship allows.", "failed")
        if target.get("type") not in (spec.get("to") or []):
            add("Error", "relationship-target", where, f"{where} cannot end at a {target.get('type')} node.", "Use a target type this relationship allows.", "failed")
    for relationship_type in schema.get("prohibitedCycles") or []:
        for cycle in _cycles(graph, relationship_type):
            add("Error", "prohibited-cycle", relationship_type, f"{relationship_type} cycle: {cycle}.", "Remove one relationship. Other cycles are allowed when the schema does not prohibit them.", "failed")
    return findings


def _type_ok(value: Any, expected: str) -> bool:
    if expected == "string":
        return isinstance(value, str)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    return True


def compare_graphs(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    old_nodes = {node["id"]: node for node in before.get("nodes") or []}
    new_nodes = {node["id"]: node for node in after.get("nodes") or []}
    old_rels = {item["id"]: item for item in before.get("relationships") or []}
    new_rels = {item["id"]: item for item in after.get("relationships") or []}
    changes = []
    for node_id in sorted(set(old_nodes) | set(new_nodes)):
        if node_id not in new_nodes:
            changes.append({"kind": "node-removed", "id": node_id, "classification": "potential drift"})
        elif node_id not in old_nodes:
            changes.append({"kind": "node-added", "id": node_id, "classification": "expected difference"})
        elif old_nodes[node_id] != new_nodes[node_id]:
            changes.append({"kind": "node-changed", "id": node_id, "classification": "potential drift"})
    for rel_id in sorted(set(old_rels) | set(new_rels)):
        if rel_id not in new_rels:
            changes.append({"kind": "relationship-removed", "id": rel_id, "classification": "potential drift"})
        elif rel_id not in old_rels:
            changes.append({"kind": "relationship-added", "id": rel_id, "classification": "expected difference"})
        elif old_rels[rel_id] != new_rels[rel_id]:
            changes.append({"kind": "relationship-changed", "id": rel_id, "classification": "potential drift"})
    return {"changes": changes, "note": "Comparison does not change either graph. A difference is not a defect."}


def instantiate(graph: dict[str, Any], template_id: str, prefix: str) -> dict[str, Any]:
    template = TEMPLATES.get(template_id)
    if template is None:
        raise GraphError(f"No template {template_id}.")
    prefix = _safe_id(prefix)
    updated = deepcopy(graph)
    keys = {}
    for node in template["nodes"]:
        node_id = _safe_id(f"{prefix}-{node['key']}")
        if any(item["id"] == node_id for item in updated["nodes"]):
            raise GraphError(f"Node {node_id} already exists. Choose another prefix.")
        keys[node["key"]] = node_id
        updated["nodes"].append({"id": node_id, "type": node["type"], "x": 40 + 260 * (len(keys) - 1), "y": 80, "properties": deepcopy(node["properties"])})
    for item in template["relationships"]:
        relationship_id = _safe_id(f"{prefix}-{item['key']}")
        updated["relationships"].append({
            "id": relationship_id,
            "type": item["type"],
            "source": keys[item["source"]],
            "target": keys[item["target"]],
            "properties": {},
        })
    updated["version"] = int(updated.get("version") or 1) + 1
    updated["provenance"] = {**updated.get("provenance", {}), "template": template_id, "templateGeneric": True, "templateSynthetic": True}
    return updated


def generate_instances(graph: dict[str, Any], known_types: set[str] | None = None) -> dict[str, Any]:
    """Candidate UDT instances for equipment nodes that name a UDT explicitly. Nothing is inferred from the node name."""

    tags = []
    skipped = []
    for node in graph.get("nodes") or []:
        if node.get("type") != "equipment":
            continue
        props = node.get("properties") or {}
        udt_type = props.get("udtType") or ""
        if not udt_type:
            skipped.append({"node": node["id"], "reason": "No explicit udtType. The node name was not used as a type."})
            continue
        if known_types is not None and udt_type not in known_types:
            skipped.append({"node": node["id"], "reason": f"UDT {udt_type} is not in the open document."})
            continue
        instance: dict[str, Any] = {"name": str(props.get("instanceName") or props.get("name") or node["id"]), "tagType": "UdtInstance", "typeId": udt_type}
        if isinstance(props.get("parameters"), dict):
            instance["parameters"] = props["parameters"]
        tags.append(instance)
    return {
        "document": {"name": "GraphInstances", "tagType": "Folder", "tags": tags},
        "skipped": skipped,
        "note": "Candidate instances only. They are not written to a gateway.",
    }


def to_csv(graph: dict[str, Any]) -> dict[str, str]:
    nodes = io.StringIO()
    writer = csv.DictWriter(nodes, fieldnames=["id", "type", "x", "y", "name", "udtType", "tagPath", "faceplate"])
    writer.writeheader()
    for node in graph.get("nodes") or []:
        props = node.get("properties") or {}
        writer.writerow({"id": node["id"], "type": node["type"], "x": node.get("x", 0), "y": node.get("y", 0), "name": props.get("name", ""), "udtType": props.get("udtType", ""), "tagPath": props.get("tagPath", ""), "faceplate": props.get("faceplate", "")})
    rels = io.StringIO()
    rel_writer = csv.DictWriter(rels, fieldnames=["id", "type", "source", "target"])
    rel_writer.writeheader()
    for item in graph.get("relationships") or []:
        rel_writer.writerow({"id": item["id"], "type": item["type"], "source": item["source"], "target": item["target"]})
    return {"nodes": nodes.getvalue(), "relationships": rels.getvalue()}


def from_document(document: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(document, dict) or document.get("format") != FORMAT:
        raise GraphError(f"A graph file must be {FORMAT}.")
    document = deepcopy(document)
    document["id"] = _safe_id(str(document.get("id") or ""))
    document.setdefault("nodes", [])
    document.setdefault("relationships", [])
    document.setdefault("schema", deepcopy(GENERIC_SCHEMA))
    document.setdefault("role", "candidate")
    document.setdefault("version", 1)
    document.setdefault("provenance", {"source": "import", "generic": bool(document["schema"].get("generic", True))})
    return document


class GraphStore:
    def __init__(self, folder: Path):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)

    def _path(self, graph_id: str) -> Path:
        return self.folder / f"{_safe_id(graph_id)}.json"

    def _history(self, graph_id: str) -> Path:
        return self.folder / f"{_safe_id(graph_id)}.history.json"

    def list_graphs(self) -> list[dict[str, Any]]:
        rows = []
        for path in sorted(self.folder.glob("*.json")):
            if path.name.endswith(".history.json"):
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            rows.append({"id": data.get("id"), "role": data.get("role"), "version": data.get("version"), "nodes": len(data.get("nodes") or []), "relationships": len(data.get("relationships") or [])})
        return rows

    def load(self, graph_id: str) -> dict[str, Any]:
        path = self._path(graph_id)
        if not path.is_file():
            raise GraphError(f"No graph {graph_id}.")
        return json.loads(path.read_text(encoding="utf-8"))

    def create(self, graph_id: str, role: str = "candidate") -> dict[str, Any]:
        path = self._path(graph_id)
        if path.exists():
            raise GraphError(f"Graph {graph_id} already exists and was not overwritten.")
        graph = blank(graph_id, role)
        self._write(graph, {"undo": [], "redo": []})
        return graph

    def save_new(self, graph: dict[str, Any]) -> dict[str, Any]:
        if self._path(graph["id"]).exists():
            raise GraphError(f"Graph {graph['id']} already exists and was not overwritten.")
        self._write(graph, {"undo": [], "redo": []})
        return graph

    def import_graph(self, document: dict[str, Any]) -> dict[str, Any]:
        graph = from_document(document)
        path = self._path(graph["id"])
        if path.exists():
            raise GraphError(f"Graph {graph['id']} already exists and was not overwritten.")
        self._write(graph, {"undo": [], "redo": []})
        return graph

    def clone(self, graph_id: str, new_id: str) -> dict[str, Any]:
        source = self.load(graph_id)
        cloned = deepcopy(source)
        cloned["id"] = _safe_id(new_id)
        cloned["role"] = "candidate"
        cloned["provenance"] = {**cloned.get("provenance", {}), "clonedFrom": source["id"]}
        path = self._path(cloned["id"])
        if path.exists():
            raise GraphError(f"Graph {cloned['id']} already exists and was not overwritten.")
        self._write(cloned, {"undo": [], "redo": []})
        if self.load(graph_id) != source:
            raise GraphError("Cloning changed the original graph.")
        return cloned

    def apply(self, graph_id: str, op: dict[str, Any]) -> dict[str, Any]:
        current = self.load(graph_id)
        if current.get("role") == "baseline":
            raise GraphError("This graph is a baseline. Clone it before editing.")
        updated = apply_op(current, op)
        history = self._load_history(graph_id)
        history["undo"].append(current)
        history["undo"] = history["undo"][-HISTORY_LIMIT:]
        history["redo"] = []
        self._write(updated, history)
        return updated

    def undo(self, graph_id: str) -> dict[str, Any]:
        return self._step(graph_id, "undo", "redo")

    def redo(self, graph_id: str) -> dict[str, Any]:
        return self._step(graph_id, "redo", "undo")

    def _step(self, graph_id: str, source_key: str, dest_key: str) -> dict[str, Any]:
        current = self.load(graph_id)
        if current.get("role") == "baseline":
            raise GraphError("This graph is a baseline. Clone it before editing.")
        history = self._load_history(graph_id)
        if not history[source_key]:
            raise GraphError(f"Nothing to {source_key}.")
        restored = history[source_key].pop()
        history[dest_key].append(current)
        self._write(restored, history)
        return restored

    def instantiate(self, graph_id: str, template_id: str, prefix: str) -> dict[str, Any]:
        current = self.load(graph_id)
        if current.get("role") == "baseline":
            raise GraphError("This graph is a baseline. Clone it before editing.")
        updated = instantiate(current, template_id, prefix)
        history = self._load_history(graph_id)
        history["undo"].append(current)
        history["redo"] = []
        self._write(updated, history)
        return updated

    def _load_history(self, graph_id: str) -> dict[str, Any]:
        path = self._history(graph_id)
        if not path.is_file():
            return {"undo": [], "redo": []}
        return json.loads(path.read_text(encoding="utf-8"))

    def _write(self, graph: dict[str, Any], history: dict[str, Any]) -> None:
        target = self._path(graph["id"])
        temporary = target.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temporary.replace(target)
        self._history(graph["id"]).write_text(json.dumps(history) + "\n", encoding="utf-8")
