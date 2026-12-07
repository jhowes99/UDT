"""Propose a candidate graph from an exported equipment list.

This reads a CSV, Excel, or JSON export, for example one taken from Central.
It does not assume Central's format: a person picks which column is the tag,
the name, the upstream equipment, and so on. The column guess only pre-fills
those choices. Links come only from a column the person names, so nothing is
linked because two names look alike. The result goes through the same review
screen as a PDF.
"""

from __future__ import annotations

import json
import re
from typing import Any

from dcstudio.bulk import MAX_ROWS, BulkError, read_table
from dcstudio.graph_ocr import FORMAT, PREFIXES, TAG

FIELDS = ("id", "name", "kind", "category", "feedsFrom", "feeds", "site", "udtType", "manufacturer", "model")
LABELS = {
    "id": "Tag or id (required)",
    "name": "Display name",
    "kind": "Equipment type",
    "category": "Electrical or cooling",
    "feedsFrom": "Fed from (upstream tags)",
    "feeds": "Feeds (downstream tags)",
    "site": "Site",
    "udtType": "UDT type",
    "manufacturer": "Manufacturer",
    "model": "Model",
}
# Header words used only to pre-fill the column choices. The person confirms them.
HINTS = {
    "id": ("tag", "equipment id", "equipmentid", "asset tag", "assettag", "id", "name"),
    "name": ("display name", "description", "name", "label"),
    "kind": ("equipment type", "equipmenttype", "type", "class", "kind"),
    "category": ("category", "system", "discipline", "family"),
    "feedsFrom": ("fed from", "fedfrom", "upstream", "source", "parent", "supplied by", "feed"),
    "feeds": ("feeds", "downstream", "loads", "children"),
    "site": ("site", "facility", "building"),
    "udtType": ("udt", "udt type", "udttype", "typeid", "type id"),
    "manufacturer": ("manufacturer", "make", "vendor", "oem"),
    "model": ("model", "model number", "part number"),
}
SPLIT = re.compile(r"[;,|/\n]+|\s{2,}")
COOLING = ("crah", "crac", "chiller", "chlr", "pump", "chwp", "cwp", "tower", "cdu", "cooling", "mechanical", "hvac", "ahu")


def read_rows(data: bytes, name: str) -> list[dict[str, str]]:
    if name.lower().endswith(".json"):
        try:
            value = json.loads(data.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BulkError(f"{name} is not valid JSON.") from exc
        if isinstance(value, dict):
            value = next((item for item in value.values() if isinstance(item, list)), None)
        if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
            raise BulkError(f"{name} must be a list of objects, or an object holding one.")
        if len(value) > MAX_ROWS:
            raise BulkError(f"{name} has {len(value)} rows. The limit is {MAX_ROWS}; split the list.")
        return [{str(key): _text(item) for key, item in row.items()} for row in value]
    return read_table(data, name)


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join(_text(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value).strip()


def columns(rows: list[dict[str, str]]) -> list[str]:
    seen: list[str] = []
    for row in rows[:200]:
        for key in row:
            if key not in seen:
                seen.append(key)
    return seen


def guess_mapping(headers: list[str]) -> dict[str, str]:
    lowered = {header: header.strip().lower().replace("_", " ") for header in headers}
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for field in FIELDS:
        for hint in HINTS[field]:
            match = next((header for header, low in lowered.items() if header not in used and low == hint), None)
            if match:
                mapping[field] = match
                used.add(match)
                break
    return mapping


def _kind_of(row_kind: str, node_id: str) -> tuple[str, str]:
    """Node type and a plain label. A device stays a device; everything else is equipment."""

    text = row_kind.strip()
    if text.lower() in {"site", "facility", "building"}:
        return "site", text
    if text.lower() in {"device", "plc", "gateway", "controller", "network"}:
        return "device", text
    if text:
        return "equipment", text
    match = TAG.fullmatch(node_id.replace(" ", ""))
    if match:
        return PREFIXES[match.group("prefix")][0], PREFIXES[match.group("prefix")][2]
    return "equipment", ""


def _category(row: dict[str, str], mapping: dict[str, str], kind_label: str, node_id: str) -> str:
    stated = row.get(mapping.get("category", ""), "").strip()
    if stated:
        return stated
    text = f"{kind_label} {node_id}".lower()
    return "cooling (guessed)" if any(word in text for word in COOLING) else ""


def propose(rows: list[dict[str, str]], mapping: dict[str, str], known_types: set[str] | None = None, source: str = "export") -> dict[str, Any]:
    id_column = mapping.get("id")
    if not id_column:
        raise BulkError("Pick the column that holds each item's tag or id.")
    nodes: dict[str, dict[str, Any]] = {}
    pending: list[tuple[str, str, str, int]] = []
    sites: dict[str, int] = {}
    for number, row in enumerate(rows, start=2):
        node_id = re.sub(r"\s+", "-", row.get(id_column, "").strip())
        if not node_id:
            continue
        if node_id in nodes:
            nodes[node_id]["seen"] += 1
            continue
        kind, label = _kind_of(row.get(mapping.get("kind", ""), ""), node_id)
        udt = row.get(mapping.get("udtType", ""), "").strip()
        explicit_udt = bool(udt) and (known_types is None or udt in known_types)
        line = " | ".join(f"{key}: {value}" for key, value in row.items() if value)[:240]
        nodes[node_id] = {
            "id": node_id,
            "type": kind,
            "name": row.get(mapping.get("name", ""), "").strip() or node_id,
            "kind": label or kind,
            "category": _category(row, mapping, label, node_id),
            "manufacturer": row.get(mapping.get("manufacturer", ""), "").strip(),
            "model": row.get(mapping.get("model", ""), "").strip(),
            "page": f"row {number}",
            "line": line,
            "suggestedUdt": udt if explicit_udt else None,
            "udtInferred": False,
            "udtMissing": udt if udt and not explicit_udt else "",
            "seen": 1,
        }
        site = row.get(mapping.get("site", ""), "").strip()
        if site:
            sites.setdefault(site, number)
            nodes[node_id]["site"] = site
        for field, forward in (("feedsFrom", False), ("feeds", True)):
            cell = row.get(mapping.get(field, ""), "")
            for other in (part.strip() for part in SPLIT.split(cell) if part.strip()):
                other_id = re.sub(r"\s+", "-", other)
                source_id, target_id = (node_id, other_id) if forward else (other_id, node_id)
                pending.append((source_id, target_id, line, number))
    relationships: dict[str, dict[str, Any]] = {}
    unresolved = []
    for source_id, target_id, line, number in pending:
        if source_id == target_id:
            continue
        if source_id not in nodes or target_id not in nodes:
            missing = target_id if source_id in nodes else source_id
            unresolved.append({"from": source_id, "to": target_id, "missing": missing, "page": f"row {number}"})
            continue
        rel_id = f"r-{source_id}-{target_id}".lower()
        relationships.setdefault(rel_id, {
            "id": rel_id,
            "type": "connects",
            "source": source_id,
            "target": target_id,
            "wording": f"column {mapping.get('feedsFrom') or mapping.get('feeds')}",
            "page": f"row {number}",
            "line": line,
            "inferred": False,
        })
    site_links = []
    site = None
    if len(sites) == 1:
        name, number = next(iter(sites.items()))
        site = {"id": "site", "type": "site", "name": name, "page": f"row {number}", "line": f"{mapping.get('site')}: {name}"}
        for node in nodes.values():
            if node["type"] == "equipment" and node.get("site") == name:
                site_links.append({
                    "id": f"r-site-{node['id']}".lower(),
                    "type": "contains",
                    "source": "site",
                    "target": node["id"],
                    "wording": f"{mapping.get('site')} column says {name}",
                    "page": node["page"],
                    "line": node["line"],
                    "inferred": False,
                })
    return {
        "format": FORMAT,
        "source": source,
        "kind": "table",
        "site": site,
        "nodes": list(nodes.values()),
        "relationships": sorted(relationships.values(), key=lambda item: item["id"]),
        "siteLinks": site_links,
        "unresolved": unresolved,
        "mapping": mapping,
        "note": (
            "Read from an exported list. Links come only from the column you named. A tag that a row points at but that has no row of its own is listed as unresolved, not created."
        ),
    }
