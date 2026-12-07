"""Propose a candidate graph from the text of a PDF or image.

The text comes from the same local OCR reader as register maps. Equipment
nodes come only from equipment tags written on the page, such as UPS-1A.
Links come only from explicit wording on one line, such as "UPS-1A feeds
PDU-2B" or "PDU-2B fed from UPS-1A". Two tags on the same line are not linked
because of that. A suggested UDT type comes from the tag prefix, so it is an
inference: it is shown, and it is used only when the person ticks it.
Nothing is created until a person picks what to keep.
"""

from __future__ import annotations

import re
from typing import Any

from dcstudio.graph import GraphError, apply_op, blank

FORMAT = "dcstudio-graph-ocr/1"

# Tag prefix -> (node type, class UDT path under DataCenter/, plain label).
# A prefix without a class here still becomes a node, with no UDT suggestion.
PREFIXES: dict[str, tuple[str, str | None, str]] = {
    "UPS": ("equipment", "Electrical/UPS/UPS", "UPS"),
    "PDU": ("equipment", "Electrical/PDU/PDU", "PDU"),
    "RPP": ("equipment", "Electrical/RPP/RPP", "Remote power panel"),
    "ATS": ("equipment", "Electrical/Transfer/ATS", "Automatic transfer switch"),
    "STS": ("equipment", "Electrical/Transfer/STS", "Static transfer switch"),
    "GEN": ("equipment", "Electrical/Generator/Generator", "Generator"),
    "PM": ("equipment", "Electrical/Meter/PowerMeter", "Power meter"),
    "CB": ("equipment", "Electrical/Switchgear/Breaker", "Breaker"),
    "BRKR": ("equipment", "Electrical/Switchgear/Breaker", "Breaker"),
    "BMON": ("equipment", "Electrical/Battery/BatteryMonitor", "Battery monitor"),
    "SWGR": ("equipment", None, "Switchgear"),
    "SWBD": ("equipment", None, "Switchboard"),
    "MSB": ("equipment", None, "Main switchboard"),
    "XFMR": ("equipment", None, "Transformer"),
    "CRAH": ("equipment", "Mechanical/Cooling/CRAH", "CRAH"),
    "CRAC": ("equipment", "Mechanical/Cooling/CRAC", "CRAC"),
    "CHLR": ("equipment", "Mechanical/Plant/Chiller", "Chiller"),
    "CHWP": ("equipment", "Mechanical/Plant/Pump", "Chilled water pump"),
    "CWP": ("equipment", "Mechanical/Plant/Pump", "Condenser water pump"),
    "PUMP": ("equipment", "Mechanical/Plant/Pump", "Pump"),
    "CT": ("equipment", "Mechanical/Plant/CoolingTower", "Cooling tower"),
    "CDU": ("equipment", "Mechanical/Liquid/CDU", "Coolant distribution unit"),
    "FACP": ("equipment", "Environment/LifeSafety/FirePanel", "Fire alarm panel"),
    "LDS": ("equipment", "Environment/Sensors/LeakDetection", "Leak detection"),
    "THS": ("equipment", "Environment/Sensors/TempHumidity", "Temperature and humidity sensor"),
    "PLC": ("device", None, "PLC"),
    "GW": ("device", None, "Gateway"),
}

_prefix = "|".join(sorted(PREFIXES, key=len, reverse=True))
TAG = re.compile(r"(?<![A-Za-z0-9])(?P<prefix>" + _prefix + r")[-_]?(?P<number>\d{1,3}[A-Z]{0,2}(?:[-.]\d{1,3}[A-Z]{0,2})?)(?![A-Za-z0-9])")

# A synthetic one-line, written the way a drawing note might read. It is not a real site.
DEMO_SOURCE = "demo-one-line.txt (synthetic example)"
DEMO_TEXT = """Site: DEMO-1 (synthetic example, not a real site)
GEN-1 -> ATS-1
ATS-1 feeds SWGR-1
SWGR-1 feeds UPS-1A
SWGR-1 feeds UPS-1B
UPS-1A feeds PDU-1A
UPS-1B feeds PDU-1B
STS-1 fed from PDU-1A
PM-1 monitors UPS-1A
CRAH-01 and CRAH-02 cool Hall 1
"""
# Explicit link wording. The first group feeds the second unless the phrase is reversed.
FORWARD = re.compile(r"\b(?:feeds|supplies|serves|powers)\b|->|→|=>", re.IGNORECASE)
REVERSE = re.compile(r"\b(?:fed\s+(?:from|by)|supplied\s+(?:from|by)|powered\s+(?:from|by)|served\s+by)\b|<-|←", re.IGNORECASE)
SITE = re.compile(r"\b(?:site|facility|building)\s*[:#-]\s*(?P<name>[A-Za-z0-9][A-Za-z0-9 ._-]{0,40})", re.IGNORECASE)


def _node_id(prefix: str, number: str) -> str:
    return f"{prefix}-{number}".upper().replace(" ", "")


def _udt_for(prefix: str, known_types: set[str] | None) -> str | None:
    path = PREFIXES[prefix][1]
    if path is None:
        return None
    type_id = f"DataCenter/{path}"
    if known_types is not None and type_id not in known_types:
        return None
    return type_id


def propose(pages: list[dict[str, Any]], known_types: set[str] | None = None, source: str = "document") -> dict[str, Any]:
    nodes: dict[str, dict[str, Any]] = {}
    relationships: dict[str, dict[str, Any]] = {}
    site: dict[str, Any] | None = None
    for page in pages:
        number = page.get("page")
        for raw in str(page.get("text") or "").splitlines():
            line = raw.strip()
            if not line:
                continue
            if site is None:
                match = SITE.search(line)
                if match:
                    name = match.group("name").strip(" .-_")
                    if name:
                        site = {"id": "site", "type": "site", "name": name, "page": number, "line": line}
            found = []
            for match in TAG.finditer(line):
                node_id = _node_id(match.group("prefix"), match.group("number"))
                found.append((match.start(), match.end(), node_id))
                if node_id not in nodes:
                    prefix = match.group("prefix")
                    kind, _, label = PREFIXES[prefix]
                    nodes[node_id] = {
                        "id": node_id,
                        "type": kind,
                        "name": node_id,
                        "kind": label,
                        "page": number,
                        "line": line,
                        "suggestedUdt": _udt_for(prefix, known_types) if kind == "equipment" else None,
                        "udtInferred": True,
                        "seen": 1,
                    }
                else:
                    nodes[node_id]["seen"] += 1
            for (a_start, a_end, a_id), (b_start, _, b_id) in zip(found, found[1:]):
                if a_id == b_id:
                    continue
                between = line[a_end:b_start]
                if FORWARD.search(between):
                    source_id, target_id = a_id, b_id
                elif REVERSE.search(between):
                    source_id, target_id = b_id, a_id
                else:
                    continue
                rel_id = f"r-{source_id}-{target_id}".lower()
                relationships.setdefault(rel_id, {
                    "id": rel_id,
                    "type": "connects",
                    "source": source_id,
                    "target": target_id,
                    "wording": between.strip(),
                    "page": number,
                    "line": line,
                    "inferred": False,
                })
    contains = []
    if site is not None:
        for node in nodes.values():
            if node["type"] == "equipment":
                contains.append({
                    "id": f"r-site-{node['id']}".lower(),
                    "type": "contains",
                    "source": "site",
                    "target": node["id"],
                    "wording": f"The document names site {site['name']}. That it contains {node['id']} is assumed.",
                    "page": site["page"],
                    "line": site["line"],
                    "inferred": True,
                })
    return {
        "format": FORMAT,
        "source": source,
        "site": site,
        "nodes": sorted(nodes.values(), key=lambda item: (item["page"] or 0, item["id"])),
        "relationships": sorted(relationships.values(), key=lambda item: item["id"]),
        "siteLinks": contains,
        "note": (
            "Proposed from text found in the document. Nothing is created until you pick what to keep. "
            "Links come only from wording such as 'feeds' or 'fed from'. Suggested UDT types come from the tag prefix and are not applied unless you tick them."
        ),
    }


def build_graph(graph_id: str, picked: dict[str, Any], source: str, sha256: str = "") -> dict[str, Any]:
    """A new candidate graph from the rows a person kept."""

    graph = blank(graph_id, "candidate")
    nodes = picked.get("nodes") or []
    links = picked.get("relationships") or []
    if not nodes:
        raise GraphError("Pick at least one node to keep.")
    columns: dict[str, int] = {}
    for item in nodes:
        node_type = str(item.get("type") or "equipment")
        row = {"site": 0, "equipment": 1, "device": 2}.get(node_type, 1)
        column = columns.get(node_type, 0)
        columns[node_type] = column + 1
        properties = {"name": str(item.get("name") or item.get("id") or "")}
        if item.get("udtType"):
            properties["udtType"] = str(item["udtType"])
        for key in ("category", "manufacturer", "model", "kind"):
            if item.get(key):
                properties[key] = str(item[key])
        properties["sourcePage"] = str(item.get("page") or "")
        properties["sourceLine"] = str(item.get("line") or "")[:200]
        graph = apply_op(graph, {"op": "add-node", "id": str(item.get("id") or ""), "type": node_type, "x": 40 + column * 200, "y": 40 + row * 120, "properties": properties})
    kept = {node["id"] for node in graph["nodes"]}
    skipped = []
    for item in links:
        if item.get("source") not in kept or item.get("target") not in kept:
            skipped.append({"id": item.get("id"), "reason": "One end of the link was not kept."})
            continue
        graph = apply_op(graph, {
            "op": "add-relationship",
            "id": str(item.get("id") or ""),
            "type": str(item.get("type") or "connects"),
            "source": item["source"],
            "target": item["target"],
            "properties": {"wording": str(item.get("wording") or ""), "inferred": bool(item.get("inferred"))},
        })
    graph = apply_op(graph, {"op": "layout"})
    graph["version"] = 1
    graph["provenance"] = {
        "source": str(picked.get("kind") or "ocr"),
        "document": source,
        "sha256": sha256 or "unknown",
        "generic": True,
        "reviewedBy": "the person who picked these rows",
        "note": "Read from an exported list. Check it against the source before relying on it." if picked.get("kind") == "table" else "Read from a document by OCR. Check it against the drawing before relying on it.",
    }
    return {"graph": graph, "skipped": skipped}
