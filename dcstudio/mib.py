"""Read SNMP MIB files and suggest OIDs for a UDT's Oid_ address parameters.

A MIB states its own OIDs, so nothing here is guessed: every suggestion is an
object the vendor's file defines, with its syntax, units and description. A
person still picks each one and signs it off in Device addresses.

Scalars are read at OID.0. Table columns need a row index; phases L1, L2, L3
suggest rows 1, 2, 3, and anything else suggests row 1 for the person to check.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from dcstudio.addresses import point_name
from dcstudio.ignition import IgnitionNode, effective_node, members_of, parameter_keys

MAX_MIB_BYTES = 8_000_000
ROOTS = {
    "iso": "1", "org": "1.3", "dod": "1.3.6", "internet": "1.3.6.1", "directory": "1.3.6.1.1", "mgmt": "1.3.6.1.2",
    "mib-2": "1.3.6.1.2.1", "system": "1.3.6.1.2.1.1", "interfaces": "1.3.6.1.2.1.2", "experimental": "1.3.6.1.3",
    "private": "1.3.6.1.4", "enterprises": "1.3.6.1.4.1", "snmpV2": "1.3.6.1.6",
}
NUMERIC = ("INTEGER", "Integer32", "Unsigned32", "Gauge32", "Gauge", "Counter32", "Counter", "Counter64", "TimeTicks", "PositiveInteger", "NonNegativeInteger")
TEXT = ("DisplayString", "OCTET STRING", "SnmpAdminString")

_ASSIGN = re.compile(
    r"^[ \t]*([a-zA-Z][\w-]*)\s+(OBJECT IDENTIFIER|OBJECT-TYPE|MODULE-IDENTITY|OBJECT-IDENTITY|OBJECT-GROUP|NOTIFICATION-GROUP|MODULE-COMPLIANCE)\b(.*?)::=\s*\{([^}]*)\}",
    re.S | re.M,
)
_MODULE = re.compile(r"^[ \t]*([A-Z][\w-]*)\s+DEFINITIONS\s*::=\s*BEGIN", re.M)
_TOKEN = re.compile(r"([a-zA-Z][\w-]*)\s*\(\s*(\d+)\s*\)|([a-zA-Z][\w-]*)|(\d+)")


class MibError(ValueError):
    pass


def _strip_comments(text: str) -> str:
    out = []
    for line in text.splitlines():
        cut, quoted, index = len(line), False, 0
        while index < len(line):
            if line[index] == '"':
                quoted = not quoted
            elif not quoted and line.startswith("--", index):
                cut = index
                break
            index += 1
        out.append(line[:cut])
    return "\n".join(out)


def _field(body: str, name: str) -> str:
    match = re.search(rf"\b{name}\s+(.*?)(?=\n\s*(?:SYNTAX|UNITS|MAX-ACCESS|ACCESS|STATUS|DESCRIPTION|REFERENCE|INDEX|AUGMENTS|DEFVAL)\b|\Z)", body, re.S)
    return " ".join(match.group(1).split()) if match else ""


def parse(files: list[tuple[str, bytes]]) -> dict[str, Any]:
    """Every object the files define, with resolved numeric OIDs. Several files resolve against each other."""

    nodes: dict[str, dict[str, Any]] = {}
    modules = []
    for name, data in files:
        if len(data) > MAX_MIB_BYTES:
            raise MibError(f"{name} is larger than {MAX_MIB_BYTES // 1_000_000} MB.")
        text = _strip_comments(data.decode("utf-8", "replace"))
        module = _MODULE.search(text)
        if not module:
            raise MibError(f"{name} is not a MIB file: it has no 'DEFINITIONS ::= BEGIN' line.")
        modules.append({"file": name, "module": module.group(1), "sha256": hashlib.sha256(data).hexdigest()})
        text = re.sub(r"\bIMPORTS\b.*?;", "", text, count=1, flags=re.S)
        for match in _ASSIGN.finditer(text):
            label, kind, body, value = match.groups()
            parts = [(named or word, number or digits) for named, number, word, digits in _TOKEN.findall(value)]
            if not parts:
                continue
            description = re.search(r'DESCRIPTION\s+"(.*?)"', body, re.S)
            nodes[label] = {
                "name": label, "macro": kind, "module": module.group(1), "file": name, "parts": parts,
                "syntax": _field(body, "SYNTAX"), "units": (re.search(r'UNITS\s+"([^"]*)"', body) or [None, ""])[1],
                "access": _field(body, "MAX-ACCESS") or _field(body, "ACCESS"),
                "description": " ".join(description.group(1).split()) if description else "",
                "definition": f"{label} {kind} ::= {{ {' '.join(value.split())} }}",
            }
    if not modules:
        raise MibError("No MIB files given.")

    def resolve(label: str, seen: frozenset[str] = frozenset()) -> str | None:
        node = nodes.get(label)
        if node is None:
            return ROOTS.get(label)
        if "oid" in node:
            return node["oid"]
        if label in seen:
            return None
        numbers: list[str] = []
        for index, (word, number) in enumerate(node["parts"]):
            if index == 0 and word and not number:
                base = resolve(word, seen | {label})
                if base is None:
                    return None
                numbers.append(base)
            elif number:
                numbers.append(number)
            elif word in ROOTS:
                numbers = [ROOTS[word]]
            else:
                return None
        node["oid"] = ".".join(numbers)
        return node["oid"]

    unresolved = sorted({
        node["parts"][0][0] for label, node in nodes.items()
        if resolve(label) is None and node["parts"][0][0] and node["parts"][0][0] not in nodes
    })
    objects = []
    for node in nodes.values():
        if node["macro"] != "OBJECT-TYPE" or "oid" not in node:
            continue
        parent = nodes.get(node["parts"][0][0] or "", {})
        if node["syntax"].startswith("SEQUENCE OF"):
            shape = "table"
        elif parent.get("syntax", "").startswith("SEQUENCE OF"):
            shape = "entry"
        elif nodes.get(parent.get("parts", [("", "")])[0][0] or "", {}).get("syntax", "").startswith("SEQUENCE OF"):
            shape = "column"
        else:
            shape = "scalar"
        if shape in ("table", "entry") or "not-accessible" in node["access"]:
            continue
        objects.append({key: node[key] for key in ("name", "module", "file", "oid", "syntax", "units", "access", "description", "definition")} | {"shape": shape})
    return {"modules": modules, "objects": sorted(objects, key=lambda o: [int(p) for p in o["oid"].split(".")]), "unresolved": unresolved}


def _words(text: str) -> set[str]:
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", text.replace("_", " ").replace("/", " "))
    return {word.lower() for word in re.findall(r"[A-Za-z]+", spaced) if len(word) > 1}


PHASE = re.compile(r"L([123])$")
SYNONYMS = {"kw": {"watts", "power"}, "kva": {"va", "power"}, "runtime": {"remaining", "minutes", "time"},
            "seconds": {"time"}, "temperature": {"temp"}, "charge": {"capacity"}, "alarm": {"alarms"}, "firmware": {"version", "software"},
            "manufacturer": {"vendor"}, "serial": {"serial"}, "model": {"model"}}


def suggest(types: dict[str, IgnitionNode], type_id: str, mib: dict[str, Any], limit: int = 5) -> list[dict[str, Any]]:
    """Candidate MIB objects for each Oid_ parameter of a UDT, best first. Never picks one."""

    if type_id not in types:
        raise MibError(f"Unknown UDT {type_id!r}.")
    effective = effective_node(types, type_id)
    keys = [key for key in parameter_keys(effective) if key.startswith("Oid_")]
    if not keys:
        raise MibError(f"{type_id} has no Oid_ address parameters. Pick an SNMP UDT, for example UPS_SNMP or a child of it.")
    kinds = {member.path.replace("/", "_"): member.data_type for member in members_of(effective)}
    rows = []
    for key in keys:
        point = point_name(key)
        phase = PHASE.search(point)
        wanted = _words(PHASE.sub("", point))
        for word in list(wanted):
            wanted |= SYNONYMS.get(word, set())
        kind = kinds.get(point, "")
        scored = []
        for item in mib["objects"]:
            named = len(wanted & _words(item["name"]))
            if not named:
                continue
            score = named * 3 + len(wanted & _words(item["description"]))
            numeric = any(item["syntax"].startswith(t) for t in NUMERIC)
            text = any(item["syntax"].startswith(t) for t in TEXT)
            if kind == "String" and numeric or kind in ("Float4", "Float8", "Int4", "Int2", "Boolean") and text:
                score -= 3
            if item["shape"] == "column" and phase:
                score += 1
            scored.append((score, item))
        scored.sort(key=lambda pair: -pair[0])
        candidates = []
        for score, item in scored[:limit]:
            row = int(phase.group(1)) if phase and item["shape"] == "column" else 1
            oid = item["oid"] + (".0" if item["shape"] == "scalar" else f".{row}")
            notes = []
            if item["shape"] == "column":
                notes.append(f"Table column: row {row} is a guess. Check which row this UPS uses.")
            if kind == "Boolean" and "{" in item["syntax"]:
                notes.append("This object returns a number code, not true or false. Map it with an expression tag instead.")
            if item["units"]:
                notes.append(f"Units in the MIB: {item['units']}. Check whether a scale is needed.")
            candidates.append({**item, "address": oid, "row": None if item["shape"] == "scalar" else row, "score": score, "notes": notes})
        rows.append({"key": key, "point": point, "dataType": kind, "candidates": candidates})
    return rows
