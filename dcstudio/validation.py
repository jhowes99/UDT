"""Validation issues and the checks that run on UDT type documents.

Severity order: info, warning, error, blocking. Production-ready export needs
no error and no blocking issue. Warnings are reported, never dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from dcstudio.ignition import BOUND_PROPERTIES, IgnitionNode, effective_node, inheritance_cycles, members_of, missing_type_refs, parameter_keys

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
    for where, chain in nesting_cycles(types):
        issues.append(Issue(BLOCKING, "nested-self", f"This UDT contains an instance of itself: {chain}.", where))
    for ref in sorted(set(missing_type_refs(document, types))):
        issues.append(Issue(ERROR, "missing-type", f"Type {ref} is referenced but not in the document.", ref))
    for type_id, node in types.items():
        issues.extend(_check_type(type_id, node, types, target))
        issues.extend(release_checks(type_id, types))
    issues.extend(_check_instances(document))
    return issues


# Checks that come from defects found in released artifacts (Project Blueprint workshop, December 2026).
# A name only suggests what a member is, so these are warnings for a person to look at, never proof.

DEVICE_POINT = re.compile(r"(position|present|closed|tripped|withdrawn)", re.IGNORECASE)
SUMMARY_ALERT = re.compile(r"^summary_?alert\d*$", re.IGNORECASE)
CONSTANT_EXPRESSIONS = frozenset({"true", "false", "1", "0"})
RELATIVE_REF = re.compile(r"\{\[\.\]([^{}]+)\}")
MAX_DEPTH = 20


def nesting_cycles(types: dict[str, IgnitionNode]) -> list[tuple[str, str]]:
    """UDTs that contain an instance of themselves, directly, through other UDTs, or through a parent.

    Each answer is (where, chain), for example ("UPS/Bypass", "UPS > Bypass is a UPS").
    A loop of parents alone is an inheritance cycle and is reported there.
    """

    edges: dict[str, list[tuple[str, str]]] = {}
    for type_id, node in types.items():
        out = [(m.props.get("typeId") or "", f"{m.path} is a {(m.props.get('typeId') or '').split('/')[-1]}") for m in members_of(node) if m.tag_type == "UdtInstance"]
        if node.type_id:
            out.append((node.type_id, f"inherits {node.type_id.split('/')[-1]}"))
        edges[type_id] = [(target, label) for target, label in out if target in types]
    found: list[tuple[str, str]] = []
    reported: set[frozenset[str]] = set()
    for start in types:
        stack: list[tuple[str, list[tuple[str, str]], bool]] = [(start, [], False)]
        seen: set[tuple[str, bool]] = set()
        while stack:
            current, path, nested = stack.pop()
            for target, label in edges.get(current, []):
                step = path + [(current, label)]
                is_nested = nested or not label.startswith("inherits ")
                if target == start and is_nested:
                    key = frozenset(item[0] for item in step)
                    if key not in reported:
                        reported.add(key)
                        chain = " > ".join([start.split("/")[-1]] + [text for _, text in step])
                        first = next((text.split(" is a ")[0] for _, text in step if " is a " in text), "")
                        found.append((f"{step[0][0]}/{first}" if first and step[0][0] == start and " is a " in step[0][1] else start, chain))
                    continue
                if (target, is_nested) in seen or len(step) > MAX_DEPTH:
                    continue
                seen.add((target, is_nested))
                stack.append((target, step, is_nested))
    return found


def release_checks(type_id: str, types: dict[str, IgnitionNode]) -> list[Issue]:
    """Checks on what a UDT definition ships with, as an instance would see it."""

    issues: list[Issue] = []
    node = types[type_id]
    for name in parameter_keys(node):
        if name != name.strip():
            issues.append(Issue(ERROR, "name-whitespace", f"Parameter {name!r} has a space at the start or end, so {{{name.strip()}}} does not find it.", type_id))
    for child, path in _walk(node):
        if child.name != child.name.strip():
            issues.append(Issue(ERROR, "name-whitespace", f"{path!r} has a space at the start or end of its name, so a reference to {child.name.strip()!r} does not find it.", f"{type_id}/{path}"))
    try:
        merged = effective_node(types, type_id)
    except (KeyError, RecursionError):
        return issues
    members = [m for m in members_of(merged) if m.tag_type == "AtomicTag"]
    reads_device = any(m.value_source == "opc" for m in members)
    for member in members:
        where = f"{type_id}/{member.path}"
        leaf = member.path.split("/")[-1].strip()
        issues.extend(_point_checks(leaf, member.value_source, member.props, where, reads_device))
    for child, path in _walk(merged):
        if child.tag_type != "AtomicTag":
            continue
        for ref in sorted(_relative_refs(child.props)):
            folder = path.split("/")[:-1]
            if not _resolves(merged, folder, ref, types, 0):
                issues.append(Issue(
                    WARNING, "reference-missing",
                    f"{path} refers to {{[.]{ref}}}, which is not a member of this UDT or of the UDT it points into. Ignition gives it Bad quality, and an alarm bound to it never fires.",
                    f"{type_id}/{path}",
                ))
    return issues


def _point_checks(leaf: str, source: str | None, props: dict[str, Any], where: str, reads_device: bool) -> list[Issue]:
    issues: list[Issue] = []
    if source == "memory" and reads_device and DEVICE_POINT.search(leaf):
        issues.append(Issue(
            WARNING, "memory-device-point",
            f"{leaf} is a memory tag, but its name looks like a point the device reports. A memory tag keeps its saved value and never reads the device.",
            where,
        ))
    if SUMMARY_ALERT.match(leaf):
        expression = str(props.get("expression") or "").strip().lower()
        if source == "memory" or (source == "expr" and expression in CONSTANT_EXPRESSIONS):
            issues.append(Issue(
                WARNING, "summary-alert-constant",
                f"{leaf} is a fixed value, not a rollup of the device's alarms, so the summary alarm never changes.",
                where,
            ))
    if leaf.upper().startswith("CMD_") and _is_on(props.get("value")):
        issues.append(Issue(
            WARNING, "command-saved-on",
            f"{leaf} is saved as {props.get('value')!r}. A button that sets it to 1 changes nothing, so its script never runs. Save command points as 0.",
            where,
        ))
    return issues


def _check_instances(document: IgnitionNode) -> list[Issue]:
    """Overrides saved on UDT instances in the tag tree (outside the UDT definitions)."""

    issues: list[Issue] = []

    def overrides(node: IgnitionNode, prefix: str) -> None:
        for child in node.children:
            path = f"{prefix}/{child.name}"
            if child.name != child.name.strip():
                issues.append(Issue(ERROR, "name-whitespace", f"{path!r} has a space at the start or end of its name.", path))
            if child.tag_type == "AtomicTag":
                source = child.props.get("valueSource")
                issues.extend(_point_checks(child.name.strip(), source, child.props, path, source == "memory"))
            overrides(child, path)

    def walk(node: IgnitionNode, prefix: str) -> None:
        for child in node.children:
            if child.tag_type == "UdtType" or (child.tag_type == "Folder" and child.name == "_types_"):
                continue
            path = f"{prefix}/{child.name}" if prefix else child.name
            if child.tag_type == "UdtInstance":
                overrides(child, path)
            elif child.tag_type == "AtomicTag" and child.name.upper().startswith("CMD_"):
                issues.extend(_point_checks(child.name, child.props.get("valueSource"), child.props, path, False))
            else:
                walk(child, path)

    walk(document, "")
    return issues


def _is_on(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return isinstance(value, str) and value.strip().lower() in {"1", "true", "on"}


def _walk(node: IgnitionNode, prefix: str = "") -> Iterable[tuple[IgnitionNode, str]]:
    for child in node.children:
        path = f"{prefix}/{child.name}" if prefix else child.name
        yield child, path
        if child.tag_type == "Folder":
            yield from _walk(child, path)


def _relative_refs(props: dict[str, Any]) -> set[str]:
    """Paths in {[.]...} references, in expressions, bindings and alarm settings. Skips text for people."""

    found: set[str] = set()

    def scan(value: Any) -> None:
        if isinstance(value, str):
            found.update(m.group(1).strip() for m in RELATIVE_REF.finditer(value) if "{" not in m.group(1))
        elif isinstance(value, dict):
            for item in value.values():
                scan(item)
        elif isinstance(value, list):
            for item in value:
                scan(item)

    for key, value in props.items():
        if key not in {"documentation", "tooltip"}:
            scan(value)
    return found


def _resolves(root: IgnitionNode, folder: list[str], ref: str, types: dict[str, IgnitionNode], depth: int) -> bool:
    """True when a relative reference names a member, or cannot be judged here (it leaves the UDT)."""

    parts = [*folder]
    for piece in ref.split("/"):
        if piece == "..":
            if not parts:
                return True
            parts.pop()
        elif piece and piece != ".":
            parts.append(piece)
    node = root
    for index, name in enumerate(parts):
        match = next((c for c in node.children if c.name == name), None)
        if match is None:
            return False
        if match.tag_type == "UdtInstance" and index < len(parts) - 1:
            if depth >= MAX_DEPTH or match.type_id not in types:
                return True
            try:
                inner = effective_node(types, match.type_id)
            except (KeyError, RecursionError):
                return True
            return _resolves(inner, [], "/".join(parts[index + 1:]), types, depth + 1)
        node = match
    return True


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
