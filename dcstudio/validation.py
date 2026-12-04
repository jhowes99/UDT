"""Validation issues and the checks that run on UDT type documents.

Severity order: info, warning, error, blocking. Production-ready export needs
no error and no blocking issue. Warnings are reported, never dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from dcstudio.ignition import BOUND_PROPERTIES, IgnitionNode, inheritance_cycles, members_of, missing_type_refs, parameter_keys

INFO = "info"
WARNING = "warning"
ERROR = "error"
BLOCKING = "blocking"

_ORDER = {INFO: 0, WARNING: 1, ERROR: 2, BLOCKING: 3}

BUILT_IN_PARAMETERS = frozenset(
    {"InstanceName", "ParentInstanceName", "PathToParentFolder", "TagName", "PathToTag", "RootInstanceName"}
)

DATA_TYPES = frozenset(
    {
        "Int1", "Int2", "Int4", "Int8", "Float4", "Float8", "Boolean", "String", "DateTime", "Text",
        "DataSet", "Document", "ByteArray",
        "Int1Array", "Int2Array", "Int4Array", "Int8Array", "Float4Array", "Float8Array",
        "BooleanArray", "StringArray", "DateTimeArray",
    }
)
VALUE_SOURCES = frozenset({"opc", "memory", "expr", "derived", "reference", "db"})
NO_HISTORY_TYPES = frozenset({"DataSet", "Document"})
WRITABLE_SOURCES = frozenset({"opc", "memory", "derived", "reference"})

_PARAM_REF = re.compile(r"(?<!\{)\{([A-Za-z_][A-Za-z0-9_]*)(?:[+\-][0-9]+)?(?:\|[^{}]*)?\}(?!\})")


@dataclass(frozen=True)
class Issue:
    severity: str
    code: str
    message: str
    where: str = ""

    def as_dict(self) -> dict[str, str]:
        return {"severity": self.severity, "code": self.code, "message": self.message, "where": self.where}


def worst(issues: Iterable[Issue]) -> str | None:
    found = [issue.severity for issue in issues]
    return max(found, key=_ORDER.__getitem__) if found else None


def blocks_production(issues: Iterable[Issue]) -> bool:
    return any(issue.severity in {ERROR, BLOCKING} for issue in issues)


def summary(issues: list[Issue]) -> dict[str, int]:
    counts = {INFO: 0, WARNING: 0, ERROR: 0, BLOCKING: 0}
    for issue in issues:
        counts[issue.severity] += 1
    return counts


def parameter_refs(value: Any) -> set[str]:
    """Parameter names referenced in a property value.

    `{Name}`, `{Name+1}` and `{Name|00}` count. Doubled braces are an escaped
    literal brace in an OPC item path and do not count.
    """

    found: set[str] = set()
    if isinstance(value, str):
        cleaned = value.replace("{{", "").replace("}}", "")
        found.update(match.group(1) for match in _PARAM_REF.finditer(cleaned))
    elif isinstance(value, dict):
        if value.get("bindType") == "parameter" and isinstance(value.get("binding"), str):
            found |= parameter_refs(value["binding"])
        else:
            for item in value.values():
                found |= parameter_refs(item)
    elif isinstance(value, list):
        for item in value:
            found |= parameter_refs(item)
    return found


def write_is_open(props: dict[str, Any]) -> bool:
    """True when a member accepts writes from anyone.

    Ignition defaults write permission to Public, so a member is open unless
    it is read-only or names at least one security level.
    """

    if props.get("readOnly") is True:
        return False
    permissions = props.get("writePermissions")
    if isinstance(permissions, dict):
        levels = permissions.get("securityLevels") or []
        if any(isinstance(level, dict) and level.get("name") and level.get("name") != "Public" for level in levels):
            return False
    return True


def validate_types(document: IgnitionNode, types: dict[str, IgnitionNode], target: str = "standard") -> list[Issue]:
    issues: list[Issue] = []
    for cycle in inheritance_cycles(types):
        issues.append(Issue(BLOCKING, "inheritance-cycle", f"Inheritance cycle {cycle}.", cycle.split(" -> ")[0]))
    for ref in sorted(set(missing_type_refs(document, types))):
        issues.append(Issue(ERROR, "missing-type", f"Type {ref} is referenced but not in the document.", ref))
    for type_id, node in types.items():
        issues.extend(_check_type(type_id, node, types, target))
    return issues


def _declared_parameters(type_id: str, types: dict[str, IgnitionNode]) -> set[str]:
    declared: set[str] = set()
    seen: set[str] = set()
    current: str | None = type_id
    while current and current in types and current not in seen:
        seen.add(current)
        declared |= set(parameter_keys(types[current]))
        current = types[current].type_id or None
    return declared


def _check_type(type_id: str, node: IgnitionNode, types: dict[str, IgnitionNode], target: str) -> list[Issue]:
    issues: list[Issue] = []
    declared = _declared_parameters(type_id, types) | BUILT_IN_PARAMETERS
    for name, spec in parameter_keys(node).items():
        if isinstance(spec, dict) and "dataType" in spec and spec["dataType"] not in DATA_TYPES:
            issues.append(Issue(ERROR, "parameter-type", f"Parameter {name} has unknown data type {spec['dataType']!r}.", type_id))
    for member in members_of(node):
        where = f"{type_id}/{member.path}"
        if member.tag_type != "AtomicTag":
            continue
        props = member.props
        if member.data_type not in DATA_TYPES:
            issues.append(Issue(ERROR, "data-type", f"Unknown data type {member.data_type!r}.", where))
        if member.value_source not in VALUE_SOURCES:
            issues.append(Issue(ERROR, "value-source", f"Unknown value source {member.value_source!r}.", where))
        if member.value_source == "opc" and not member.opc_item_path:
            issues.append(Issue(WARNING, "opc-path-missing", "OPC member has no opcItemPath. It stays unresolved.", where))
        plain = [key for key in BOUND_PROPERTIES if isinstance(props.get(key), str) and parameter_refs(props[key])]
        if plain:
            issues.append(Issue(
                ERROR, "parameter-not-bound",
                f"{', '.join(plain)} uses a {{parameter}} as plain text. Ignition only fills parameters in through a parameter binding, so every instance reads the literal text and gets Bad quality.",
                where,
            ))
        undeclared = sorted(parameter_refs(props) - declared)
        if undeclared:
            issues.append(
                Issue(ERROR, "undeclared-parameter", "References parameters the type chain does not declare: " + ", ".join(undeclared) + ".", where)
            )
        if props.get("historyEnabled") is True and member.data_type in NO_HISTORY_TYPES:
            issues.append(Issue(ERROR, "history-unsupported", f"Tag history does not support {member.data_type}.", where))
        if props.get("alarms") and member.data_type == "DataSet":
            issues.append(Issue(ERROR, "alarm-unsupported", "Alarms do not support DataSet tags.", where))
        if member.value_source in WRITABLE_SOURCES and write_is_open(props):
            issues.append(
                Issue(
                    ERROR,
                    "write-open",
                    "Member accepts writes from Public. Set readOnly or restrict writePermissions before production export.",
                    where,
                )
            )
        if target == "edge" and member.value_source == "db":
            issues.append(Issue(BLOCKING, "edge-unsupported", "Query tags need a database connection. Edge has none.", where))
    return issues
