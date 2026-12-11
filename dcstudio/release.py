"""Release checks: look at an export or a gateway backup the way a reviewer would before it goes to Copia.

Five checks, each read-only:

    points_check     a vendor points list against one UDT, point by point
    compare          the addresses, sources and parameters of two releases
    alarm_report     every alarm in a release, or what changed between two
    parent_check     each UDT's parent data type against a parent type table
    clean_check      what a production artifact should not carry

An export is a Designer tag export (.json) or an Ignition 8.3 gateway backup
(.gwbk). From a backup only these are opened: UDT definitions, tags, device
connections (name, driver, enabled) and user names with their roles. Password
fields, the internal database and certificates are never read, and the backup
itself is not kept: only what is listed here stays in memory.

A points list or a parent type table is the document the answer is checked
against. Nothing here decides an address is right. A person does.
"""

from __future__ import annotations

import copy
import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from typing import Any
from xml.etree import ElementTree

from dcstudio.backup import MAX_ENTRY, MAX_TOTAL, BackupError, read_backup_types
from dcstudio.bulk import NS, REL, BulkError, _column, read_table
from dcstudio.ignition import (
    IgnitionNode, ancestors, binding_text, effective_node, index_types, members_of, parameter_keys, parse_document, parse_node,
)
from dcstudio.package import find_secrets
from dcstudio.validation import validate_types

CORE = "config/resources/core/"
TAGS_PREFIX = CORE + "ignition/tag-definition/"
DEVICES_PREFIX = CORE + "com.inductiveautomation.opcua/device/"
USERS_PREFIX = CORE + "ignition/user-source/"
MAX_ROWS = 5000
NOT_AVAILABLE = ("E", "N/A", "NA", "NOT AVAILABLE", "NOT AVAIL", "UNAVAILABLE")
RELEASE_CODES = frozenset({
    "nested-self", "inheritance-cycle", "missing-type", "memory-device-point", "summary-alert-constant",
    "command-saved-on", "name-whitespace", "reference-missing", "secret",
})
TYPE_FAMILIES = {
    "float": {"Float4", "Float8"}, "real": {"Float4", "Float8"}, "float32": {"Float4"}, "float64": {"Float8"}, "double": {"Float8"},
    "bool": {"Boolean"}, "boolean": {"Boolean"}, "bit": {"Boolean"}, "coil": {"Boolean"}, "digital": {"Boolean"},
    "int": {"Int1", "Int2", "Int4", "Int8"}, "int16": {"Int2", "Int4"}, "uint16": {"Int2", "Int4"}, "word": {"Int2", "Int4"},
    "short": {"Int2"}, "integer": {"Int1", "Int2", "Int4", "Int8"}, "int32": {"Int4", "Int8"}, "uint32": {"Int4", "Int8"},
    "dint": {"Int4"}, "dword": {"Int4", "Int8"}, "long": {"Int8"}, "int64": {"Int8"}, "uint64": {"Int8"},
    "string": {"String", "Text"}, "char": {"String"}, "text": {"String", "Text"},
}


class ReleaseError(ValueError):
    pass


@dataclass
class Export:
    """What a release holds, read from one file."""

    name: str
    kind: str
    root: IgnitionNode
    types: dict[str, IgnitionNode]
    provider: str = ""
    providers: list[str] = field(default_factory=list)
    devices: list[dict[str, Any]] = field(default_factory=list)
    users: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, bytes] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {
            "name": self.name, "kind": self.kind, "provider": self.provider, "providers": self.providers,
            "types": len(self.types), "instances": len(instances(self.root)), "devices": len(self.devices),
            "users": len(self.users), "hasTags": has_tags(self.root),
        }


# ---------------------------------------------------------------- reading


def load_export(data: bytes, name: str, provider: str = "") -> Export:
    if name.lower().endswith(".gwbk"):
        return _load_backup(data, name, provider)
    try:
        document = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReleaseError(f"{name} is not a tag export: {exc}") from exc
    try:
        root = parse_document(document)
        types = index_types(root)
    except ValueError as exc:
        raise ReleaseError(f"{name}: {exc}") from exc
    return Export(name=name, kind="export", root=root, types=types, raw={name: data})


def from_workspace(root: IgnitionNode, label: str) -> Export:
    root = copy.deepcopy(root)
    return Export(name=label, kind="workspace", root=root, types=index_types(root))


def _load_backup(data: bytes, name: str, provider: str) -> Export:
    try:
        documents = read_backup_types(data)
    except BackupError as exc:
        raise ReleaseError(str(exc)) from exc
    providers = sorted(documents)
    chosen = provider or ("default" if "default" in documents else providers[0])
    if chosen not in documents:
        raise ReleaseError(f"The backup has no tag provider {chosen!r}. It has: {', '.join(providers)}.")
    archive = zipfile.ZipFile(io.BytesIO(data))
    total = 0
    raw: dict[str, bytes] = {}

    def read(info: zipfile.ZipInfo) -> bytes:
        nonlocal total
        if info.file_size > MAX_ENTRY:
            raise ReleaseError(f"{info.filename} is larger than {MAX_ENTRY // 1_000_000} MB.")
        total += info.file_size
        if total > MAX_TOTAL:
            raise ReleaseError("The tags in this backup are too large to read.")
        return archive.read(info)

    with archive:
        tags: dict[str, Any] = {"name": "", "tagType": "Folder", "tags": []}
        prefix = TAGS_PREFIX + chosen + "/"
        for info in sorted(archive.infolist(), key=lambda item: item.filename):
            if not info.filename.startswith(prefix) or info.filename.rsplit("/", 1)[-1] not in {"tags.json", "udts.json"}:
                continue
            body = read(info)
            raw[info.filename] = body
            try:
                nodes = json.loads(body)
            except json.JSONDecodeError as exc:
                raise ReleaseError(f"{info.filename} is not valid JSON: {exc}") from exc
            folders = info.filename[len(prefix):].split("/")[:-1]
            siblings = tags["tags"]
            for folder_name in folders:
                folder = next((item for item in siblings if item.get("name") == folder_name and item.get("tagType") == "Folder"), None)
                if folder is None:
                    folder = {"name": folder_name, "tagType": "Folder", "tags": []}
                    siblings.append(folder)
                siblings = folder["tags"]
            default = "UdtInstance" if info.filename.endswith("udts.json") else "AtomicTag"
            for node in nodes if isinstance(nodes, list) else []:
                if isinstance(node, dict) and "name" in node:
                    siblings.append({"tagType": default, **node} if "tagType" not in node else node)
        devices = _devices(archive, read)
        users = _users(archive, read)
    types_doc = documents[chosen]
    raw["udts.json"] = json.dumps(types_doc).encode("utf-8")
    try:
        root = IgnitionNode(name="", tag_type="Folder", children=[parse_node({**types_doc, "name": "_types_"}), *[parse_node(n) for n in tags["tags"]]])
        types = index_types(root)
    except ValueError as exc:
        raise ReleaseError(f"{name}: {exc}") from exc
    return Export(name=name, kind="backup", root=root, types=types, provider=chosen, providers=providers, devices=devices, users=users, raw=raw)


def _devices(archive: zipfile.ZipFile, read: Any) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for info in archive.infolist():
        if not info.filename.startswith(DEVICES_PREFIX):
            continue
        parts = info.filename[len(DEVICES_PREFIX):].split("/")
        if len(parts) != 2 or parts[1] not in {"config.json", "resource.json"}:
            continue
        device = found.setdefault(parts[0], {"name": parts[0], "driver": "", "enabled": None, "description": ""})
        try:
            body = json.loads(read(info))
        except json.JSONDecodeError:
            continue
        if parts[1] == "config.json":
            device["driver"] = str((body.get("profile") or {}).get("type") or "")
        else:
            device["enabled"] = (body.get("attributes") or {}).get("enabled")
            device["description"] = str(body.get("description") or "")[:200]
    return [found[key] for key in sorted(found)]


def _users(archive: zipfile.ZipFile, read: Any) -> list[dict[str, Any]]:
    """User names and role names only. Nothing else in the file is kept or returned."""

    found: list[dict[str, Any]] = []
    for info in archive.infolist():
        if not info.filename.startswith(USERS_PREFIX) or not info.filename.endswith("/users.json"):
            continue
        source = info.filename[len(USERS_PREFIX):].split("/")[0]
        try:
            body = json.loads(read(info))
        except json.JSONDecodeError:
            continue
        for user in body.get("users") or [] if isinstance(body, dict) else []:
            if not isinstance(user, dict) or not user.get("username"):
                continue
            roles = [r if isinstance(r, str) else str((r or {}).get("rolename") or (r or {}).get("name") or "") for r in user.get("roles") or []]
            found.append({"source": source, "username": str(user["username"]), "roles": sorted(r for r in roles if r)})
        del body
    return found


def tag_tree(root: IgnitionNode) -> list[IgnitionNode]:
    """Top-level nodes outside the UDT definitions."""

    return [child for child in root.children if not (child.tag_type == "Folder" and child.name == "_types_") and child.tag_type != "UdtType"]


def has_tags(root: IgnitionNode) -> bool:
    """True when anything outside the UDT definitions is a tag or a UDT instance."""

    def walk(node: IgnitionNode) -> bool:
        return any(child.tag_type in {"AtomicTag", "UdtInstance"} or (child.tag_type == "Folder" and walk(child)) for child in node.children)

    return any(top.tag_type in {"AtomicTag", "UdtInstance"} or (top.tag_type == "Folder" and walk(top)) for top in tag_tree(root))


def instances(root: IgnitionNode) -> list[tuple[str, IgnitionNode]]:
    found: list[tuple[str, IgnitionNode]] = []

    def walk(node: IgnitionNode, prefix: str) -> None:
        for child in node.children:
            path = f"{prefix}/{child.name}" if prefix else child.name
            if child.tag_type == "UdtInstance":
                found.append((path, child))
            if child.tag_type in {"Folder", "UdtInstance"}:
                walk(child, path)

    for top in tag_tree(root):
        if top.tag_type == "UdtInstance":
            found.append((top.name, top))
        walk(top, top.name)
    return found


def read_sheet(data: bytes, name: str, sheet: str = "") -> tuple[list[str], str, list[list[str]]]:
    """(sheet names, the sheet read, rows) from an .xlsx, or ([], "", rows) from a CSV."""

    if not name.lower().endswith(".xlsx"):
        if name.lower().endswith(".xls"):
            read_table(data, name)  # explains how to save it as .xlsx or CSV
        import csv

        text = data.decode("utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(text), dialect)]
        if len(rows) > MAX_ROWS:
            raise ReleaseError(f"{name} has more than {MAX_ROWS} rows.")
        return [], "", rows
    try:
        book = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ReleaseError("This is not an .xlsx file.") from exc
    names = set(book.namelist())
    workbook = ElementTree.fromstring(book.read("xl/workbook.xml"))
    rels = ElementTree.fromstring(book.read("xl/_rels/workbook.xml.rels"))
    targets = {r.get("Id"): r.get("Target") for r in rels}
    sheets: list[tuple[str, str]] = []
    for item in workbook.findall("m:sheets/m:sheet", NS):
        target = targets.get(item.get(REL)) or ""
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        if path in names:
            sheets.append((item.get("name") or path, path))
    if not sheets:
        raise ReleaseError("The workbook has no sheets.")
    chosen = next((s for s in sheets if s[0] == sheet), None) if sheet else None
    if sheet and chosen is None:
        raise ReleaseError(f"The workbook has no sheet {sheet!r}.")
    chosen = chosen or sheets[0]
    shared: list[str] = []
    if "xl/sharedStrings.xml" in names:
        strings = ElementTree.fromstring(book.read("xl/sharedStrings.xml"))
        shared = ["".join(t.text or "" for t in item.iter(f"{{{NS['m']}}}t")) for item in strings.findall("m:si", NS)]
    rows: list[list[str]] = []
    for row in ElementTree.fromstring(book.read(chosen[1])).iter(f"{{{NS['m']}}}row"):
        cells: dict[int, str] = {}
        for cell in row.findall("m:c", NS):
            value = cell.find("m:v", NS)
            if cell.get("t") == "s" and value is not None:
                text = shared[int(value.text or 0)]
            elif cell.get("t") == "inlineStr":
                text = "".join(t.text or "" for t in cell.iter(f"{{{NS['m']}}}t"))
            else:
                text = value.text if value is not None and value.text else ""
                if re.fullmatch(r"-?\d+\.0", text):
                    text = text[:-2]
            cells[_column(cell.get("r", ""))] = text.strip()
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
        if len(rows) > MAX_ROWS:
            raise ReleaseError(f"The sheet has more than {MAX_ROWS} rows.")
    return [s[0] for s in sheets], chosen[0], rows


def table(data: bytes, name: str, sheet: str = "", wanted: tuple[str, ...] = ()) -> dict[str, Any]:
    """The header row and the rows below it. The header is the first row that names one of the wanted columns."""

    try:
        sheets, chosen, rows = read_sheet(data, name, sheet)
    except BulkError as exc:
        raise ReleaseError(str(exc)) from exc
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if not rows:
        raise ReleaseError(f"{name} has no rows.")
    start = 0
    for index, row in enumerate(rows[:25]):
        cells = [cell.lower() for cell in row if cell.strip()]
        if len(cells) >= 2 and any(word in cell for cell in cells for word in wanted):
            start = index
            break
    header = [cell.strip() for cell in rows[start]]
    body = [{header[i]: (row[i] if i < len(row) else "") for i in range(len(header)) if header[i]} for row in rows[start + 1:]]
    return {"sheets": sheets, "sheet": chosen, "header": [h for h in header if h], "headerRow": start + 1, "rows": body}


def _guess(header: list[str], *patterns: str, avoid: tuple[str, ...] = ()) -> str:
    for pattern in patterns:
        for name in header:
            low = name.lower()
            if re.search(pattern, low) and not any(word in low for word in avoid):
                return name
    return ""


# ---------------------------------------------------------------- addresses


def resolve(text: str, params: dict[str, Any]) -> str:
    def value(match: re.Match[str]) -> str:
        spec = params.get(match.group(1))
        got = spec.get("value") if isinstance(spec, dict) else spec
        return match.group(0) if got in (None, "") else str(got)

    return re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", value, text)


def address_of(props: dict[str, Any], params: dict[str, Any]) -> str:
    """The device address part of an OPC item path, with parameters filled in. Empty when unknown."""

    raw = props.get("opcItemPath")
    if raw in (None, ""):
        return ""
    text = resolve(str(binding_text(raw)), params)
    if "]" in text:
        text = text.rsplit("]", 1)[1]
    elif ";s=" in text:
        text = text.split(";s=", 1)[1]
    text = text.strip()
    return "" if not text or re.search(r"\{[A-Za-z_]", text) else text


def register_number(text: str) -> int | None:
    """The first number in an address, after a unit id such as 1. : HR19000 -> 19000, C3 -> 3."""

    text = re.sub(r"^\s*\d+\s*\.(?=[A-Za-z])", "", str(text or ""))
    found = re.search(r"\d+", text)
    return int(found.group(0)) if found else None


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


# ---------------------------------------------------------------- 3  points list


def points_check(export: Export, type_id: str, data: bytes, name: str, sheet: str = "", columns: dict[str, str] | None = None,
                 offset: int = 0, not_available: tuple[str, ...] = NOT_AVAILABLE) -> dict[str, Any]:
    if type_id not in export.types:
        raise ReleaseError(f"No UDT {type_id!r} in {export.name}.")
    sheet_data = table(data, name, sheet, ("register", "address", "point", "key"))
    header = sheet_data["header"]
    columns = dict(columns or {})
    guessed = {
        "point": _guess(header, r"key ?name", r"point ?name", r"^key$", r"point", r"name", r"description"),
        "register": _guess(header, r"register$", r"register", r"address", r"offset", avoid=("type", "count", "size")),
        "dataType": _guess(header, r"data ?type", r"format", r"^type$", avoid=("register",)),
        "available": _guess(header, r"avail", r"^c ?/ ?e$", r"provided", r"supported"),
    }
    for key, value in guessed.items():
        columns.setdefault(key, value)
        if columns[key] and columns[key] not in header:
            raise ReleaseError(f"The sheet has no column {columns[key]!r}.")
    if not columns["point"] or not columns["register"]:
        raise ReleaseError("Pick the columns that hold the point name and the register.")
    merged = effective_node(export.types, type_id)
    params = parameter_keys(merged)
    members = [m for m in members_of(merged) if m.tag_type == "AtomicTag"]
    by_path = {_norm(m.path): m for m in members}
    by_leaf: dict[str, list[Any]] = {}
    for m in members:
        by_leaf.setdefault(_norm(m.path.split("/")[-1]), []).append(m)
    rows: list[dict[str, Any]] = []
    used: set[str] = set()
    tokens = {t.strip().upper() for t in not_available if t.strip()}
    for line, entry in enumerate(sheet_data["rows"], start=sheet_data["headerRow"] + 1):
        point = str(entry.get(columns["point"], "")).strip()
        if not point:
            continue
        register = str(entry.get(columns["register"], "")).strip()
        list_type = str(entry.get(columns["dataType"], "")).strip() if columns["dataType"] else ""
        flag = str(entry.get(columns["available"], "")).strip().upper() if columns["available"] else ""
        unavailable = flag in tokens or register.upper() in tokens
        key = _norm(point)
        member = by_path.get(key)
        note = ""
        if member is None:
            leaf = by_leaf.get(key, [])
            member = leaf[0] if len(leaf) == 1 else None
            if len(leaf) > 1:
                note = "More than one member has this name: " + ", ".join(m.path for m in leaf) + "."
        row = {"line": line, "point": point, "listRegister": register, "listType": list_type, "available": not unavailable,
               "member": member.path if member else "", "udtAddress": "", "udtType": "", "status": "", "note": note}
        if member is None:
            row["status"] = "not available" if unavailable else "not in UDT"
            rows.append(row)
            continue
        used.add(member.path)
        address = address_of(member.props, params)
        row["udtAddress"] = address
        row["udtType"] = member.data_type or ""
        if unavailable:
            row["status"] = "mapped but not available" if address else "not available"
            if address:
                row["note"] = "The list says the vendor does not provide this point, but the UDT reads an address."
        elif member.value_source != "opc":
            row["status"] = "no address in UDT"
            row["note"] = f"The member is a {member.value_source} tag."
        elif not address:
            row["status"] = "no address in UDT"
            row["note"] = "The address comes from a parameter with no value, so it is set per instance."
        else:
            want, got = register_number(register), register_number(address)
            types_ok = _types_match(list_type, member.data_type)
            if want is None:
                row["status"] = "check by hand"
                row["note"] = "The list's register has no number."
            elif got != want + offset:
                row["status"] = "different register"
                row["note"] = f"The list gives {register}" + (f" (+{offset} = {want + offset})" if offset else "") + f"; the UDT reads {address}."
            elif types_ok is False:
                row["status"] = "different type"
                row["note"] = f"The list gives {list_type}; the UDT has {member.data_type}."
            else:
                row["status"] = "match"
        rows.append(row)
    for m in members:
        if m.value_source == "opc" and m.path not in used:
            rows.append({"line": None, "point": "", "listRegister": "", "listType": "", "available": True, "member": m.path,
                         "udtAddress": address_of(m.props, params), "udtType": m.data_type or "", "status": "only in UDT",
                         "note": "The UDT reads this point, but the list does not name it."})
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {"typeId": type_id, "file": name, "sheet": sheet_data["sheet"], "sheets": sheet_data["sheets"], "header": header,
            "headerRow": sheet_data["headerRow"], "columns": columns, "offset": offset, "counts": counts, "rows": rows,
            "csv": _csv(rows, ["line", "point", "listRegister", "listType", "member", "udtAddress", "udtType", "status", "note"])}


def _types_match(list_type: str, data_type: str | None) -> bool | None:
    family = TYPE_FAMILIES.get(_norm(list_type).replace("unsigned", "u"))
    if not family or not data_type:
        return None
    return data_type in family


def _csv(rows: list[dict[str, Any]], keys: list[str]) -> str:
    import csv

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(keys)
    for row in rows:
        writer.writerow(["" if row.get(k) is None else row.get(k) for k in keys])
    return out.getvalue()


# ---------------------------------------------------------------- 4  compare releases


def _renamer(renames: list[tuple[str, str]]):
    def apply(text: str) -> str:
        for old, new in renames:
            if old:
                text = text.replace(old, new)
        return text

    return apply


def parse_renames(text: str) -> list[tuple[str, str]]:
    pairs = []
    for line in str(text or "").replace(",", "\n").splitlines():
        if "=" in line:
            old, new = line.split("=", 1)
            if old.strip():
                pairs.append((old.strip(), new.strip()))
    return pairs


def _type_view(export: Export, type_id: str) -> dict[str, dict[str, Any]]:
    merged = effective_node(export.types, type_id)
    params = parameter_keys(merged)
    view: dict[str, dict[str, Any]] = {}
    for name, spec in params.items():
        view["parameter " + name] = {"value": spec.get("value") if isinstance(spec, dict) else spec}
    for m in members_of(merged):
        if m.tag_type == "UdtInstance":
            view["member " + m.path] = {"type": m.props.get("typeId")}
        else:
            view["member " + m.path] = {"source": m.value_source, "dataType": m.data_type, "address": address_of(m.props, params) or None}
    return view


def compare(a: Export, b: Export, renames: list[tuple[str, str]] | None = None) -> dict[str, Any]:
    """What differs between two releases: per UDT (parameters, members, addresses) and per instance (parameters)."""

    rename = _renamer(renames or [])
    rows: list[dict[str, Any]] = []
    same = 0
    # Pair UDTs by id (after renames), then the rest by name when the name is unique.
    b_by_id = {rename(t): t for t in b.types}
    used_b: set[str] = set()
    matched: list[list[Any]] = []
    for t in sorted(a.types):
        right = b_by_id.get(t)
        matched.append([t, t, right])
        if right:
            used_b.add(right)
    by_leaf: dict[str, list[str]] = {}
    for t in b.types:
        if t not in used_b:
            by_leaf.setdefault(rename(t).split("/")[-1], []).append(t)
    for pair in matched:
        options = by_leaf.get(pair[0].split("/")[-1], [])
        if pair[2] is None and len(options) == 1 and options[0] not in used_b:
            pair[2] = options[0]
            used_b.add(options[0])
    matched += [[rename(t), None, t] for t in sorted(b.types) if t not in used_b]
    for label, left, right in matched:
        if left and not right:
            rows.append({"kind": "type", "where": label, "what": "UDT", "a": "present", "b": None, "status": "only in A"})
            continue
        if right and not left:
            rows.append({"kind": "type", "where": label, "what": "UDT", "a": None, "b": "present", "status": "only in B"})
            continue
        va, vb = _type_view(a, left), {rename(k): v for k, v in _type_view(b, right).items()}
        for key in sorted(set(va) | set(vb)):
            x, y = va.get(key), vb.get(key)
            if x == y:
                same += 1
                continue
            kind, what = key.split(" ", 1)
            where = label if left == right else f"{left} / {right}"
            if x is None or y is None:
                rows.append({"kind": kind, "where": where, "what": what, "a": x, "b": y, "status": "only in A" if y is None else "only in B"})
                continue
            for name in sorted(set(x) | set(y)):
                if x.get(name) != y.get(name):
                    label_what = what if kind == "parameter" else f"{what} {name}"
                    rows.append({"kind": kind, "where": where, "what": label_what, "a": x.get(name), "b": y.get(name), "status": "different"})
    ia = {path: node for path, node in instances(a.root)}
    ib = {rename(path): node for path, node in instances(b.root)}
    for path in sorted(set(ia) | set(ib)):
        x, y = ia.get(path), ib.get(path)
        if x is None or y is None:
            rows.append({"kind": "instance", "where": path, "what": "instance", "a": x.type_id if x else None, "b": y.type_id if y else None,
                         "status": "only in A" if y is None else "only in B"})
            continue
        if rename(x.type_id) != rename(y.type_id):
            rows.append({"kind": "instance", "where": path, "what": "typeId", "a": x.type_id, "b": y.type_id, "status": "different"})
        pa = {k: (v.get("value") if isinstance(v, dict) else v) for k, v in parameter_keys(x).items()}
        pb = {k: (v.get("value") if isinstance(v, dict) else v) for k, v in parameter_keys(y).items()}
        for key in sorted(set(pa) | set(pb)):
            if pa.get(key) == pb.get(key) or (isinstance(pa.get(key), str) and isinstance(pb.get(key), str) and rename(pa[key]) == rename(pb[key])):
                same += 1
                continue
            rows.append({"kind": "instance parameter", "where": path, "what": key, "a": pa.get(key), "b": pb.get(key),
                         "status": "only in A" if key not in pb else "only in B" if key not in pa else "different"})
    counts = {"same": same}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {"a": a.name, "b": b.name, "renames": renames or [], "counts": counts, "rows": rows,
            "csv": _csv(rows, ["kind", "where", "what", "a", "b", "status"])}


# ---------------------------------------------------------------- 5  alarms


def alarm_list(export: Export) -> list[dict[str, Any]]:
    """Every alarm on a UDT member (as defined on that UDT) and on an instance override."""

    found: list[dict[str, Any]] = []

    def add(where: str, props: dict[str, Any]) -> None:
        for alarm in props.get("alarms") or []:
            if not isinstance(alarm, dict):
                continue
            other = {k: v for k, v in alarm.items() if k not in {"name", "mode", "setpointA", "priority"}}
            found.append({"where": where, "alarm": str(alarm.get("name", "")), "mode": alarm.get("mode"),
                          "setpoint": binding_text(alarm["setpointA"]) if "setpointA" in alarm else None,
                          "priority": alarm.get("priority"), "other": other, "raw": alarm})

    for type_id in sorted(export.types):
        def walk(node: IgnitionNode, prefix: str) -> None:
            for child in node.children:
                path = f"{prefix}/{child.name}" if prefix else child.name
                if child.tag_type == "AtomicTag":
                    add(f"{type_id}/{path}", child.props)
                elif child.tag_type == "Folder":
                    walk(child, path)

        walk(export.types[type_id], "")
    for path, node in instances(export.root):
        def overrides(current: IgnitionNode, prefix: str) -> None:
            for child in current.children:
                where = f"{prefix}/{child.name}"
                if child.tag_type == "AtomicTag":
                    add(where, child.props)
                if child.tag_type in {"Folder", "UdtInstance"}:
                    overrides(child, where)

        overrides(node, path)
    return found


def alarm_report(a: Export, b: Export | None = None, renames: list[tuple[str, str]] | None = None) -> dict[str, Any]:
    left = alarm_list(a)
    if b is None:
        rows = [{k: v for k, v in item.items() if k != "raw"} for item in left]
        return {"a": a.name, "b": None, "counts": {"alarms": len(rows)}, "rows": rows,
                "csv": _csv([{**r, "other": json.dumps(r["other"], sort_keys=True) if r["other"] else ""} for r in rows],
                            ["where", "alarm", "mode", "setpoint", "priority", "other"])}
    rename = _renamer(renames or [])
    ka = {(item["where"], item["alarm"]): item for item in left}
    kb = {(rename(item["where"]), item["alarm"]): item for item in alarm_list(b)}
    rows = []
    unchanged = 0
    for key in sorted(set(ka) | set(kb)):
        x, y = ka.get(key), kb.get(key)
        if x and y and x["raw"] == y["raw"]:
            unchanged += 1
            continue
        if x is None or y is None:
            rows.append({"where": key[0], "alarm": key[1], "field": "", "a": "present" if x else None, "b": "present" if y else None,
                         "status": "removed" if y is None else "added"})
            continue
        for field_name in sorted(set(x["raw"]) | set(y["raw"])):
            if x["raw"].get(field_name) != y["raw"].get(field_name):
                rows.append({"where": key[0], "alarm": key[1], "field": field_name, "a": x["raw"].get(field_name),
                             "b": y["raw"].get(field_name), "status": "changed"})
    counts = {"unchanged": unchanged}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {"a": a.name, "b": b.name, "counts": counts, "rows": rows,
            "csv": _csv([{**r, "a": json.dumps(r["a"]) if isinstance(r["a"], (dict, list)) else r["a"],
                          "b": json.dumps(r["b"]) if isinstance(r["b"], (dict, list)) else r["b"]} for r in rows],
                        ["where", "alarm", "field", "a", "b", "status"])}


# ---------------------------------------------------------------- 6  parent types


def parent_check(export: Export, data: bytes, name: str, sheet: str = "", columns: dict[str, str] | None = None) -> dict[str, Any]:
    sheet_data = table(data, name, sheet, ("parent", "udt", "type"))
    header = sheet_data["header"]
    columns = dict(columns or {})
    columns.setdefault("udt", _guess(header, r"^udt", r"data ?type$", r"device", r"udt", r"name", r"type", avoid=("parent",)))
    columns.setdefault("parent", _guess(header, r"parent"))
    for key in ("udt", "parent"):
        if not columns[key] or columns[key] not in header:
            raise ReleaseError("Pick the column that holds the UDT and the column that holds its parent data type.")
    by_leaf: dict[str, list[str]] = {}
    for type_id in export.types:
        by_leaf.setdefault(type_id.split("/")[-1].lower(), []).append(type_id)
    rows: list[dict[str, Any]] = []
    for line, entry in enumerate(sheet_data["rows"], start=sheet_data["headerRow"] + 1):
        udt = str(entry.get(columns["udt"], "")).strip()
        expected = str(entry.get(columns["parent"], "")).strip()
        if not udt:
            continue
        ids = [udt] if udt in export.types else by_leaf.get(udt.split("/")[-1].lower(), [])
        if not ids:
            rows.append({"line": line, "udt": udt, "expected": expected, "actual": "", "status": "not in release"})
            continue
        for type_id in ids:
            chain = list(reversed([type_id, *ancestors(export.types, type_id)]))
            actual = export.types[type_id].type_id
            if ">" in expected:
                want = [part.strip().lower() for part in expected.split(">") if part.strip()]
                got = [item.split("/")[-1].lower() for item in chain]
                ok = got[-len(want):] == want
                shown = " > ".join(item.split("/")[-1] for item in chain)
            else:
                ok = bool(actual) and (actual.lower() == expected.lower() or actual.split("/")[-1].lower() == expected.split("/")[-1].lower())
                ok = ok or (not expected and not actual)
                shown = actual
            rows.append({"line": line, "udt": type_id, "expected": expected, "actual": shown or "(none)", "status": "match" if ok else "different"})
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {"file": name, "sheet": sheet_data["sheet"], "sheets": sheet_data["sheets"], "header": header, "columns": columns,
            "counts": counts, "rows": rows, "csv": _csv(rows, ["line", "udt", "expected", "actual", "status"])}


# ---------------------------------------------------------------- 7  clean release


def used_types(export: Export) -> set[str]:
    used: set[str] = set()
    pending = [node.type_id for _, node in instances(export.root) if node.type_id]
    while pending:
        current = pending.pop()
        if current in used or current not in export.types:
            continue
        used.add(current)
        pending.extend(ancestors(export.types, current))
        pending.extend(m.props.get("typeId") or "" for m in members_of(export.types[current]) if m.tag_type == "UdtInstance")
    return used


def _strings(node: IgnitionNode) -> list[str]:
    found: list[str] = []

    def scan(value: Any) -> None:
        if isinstance(value, str):
            found.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                scan(item)
        elif isinstance(value, list):
            for item in value:
                scan(item)

    def walk(current: IgnitionNode) -> None:
        scan(current.props)
        for child in current.children:
            walk(child)

    walk(node)
    return found


def clean_check(export: Export) -> dict[str, Any]:
    """What a production artifact should not carry, for a reviewer to confirm. Every finding is a question, not a verdict."""

    findings: list[dict[str, Any]] = []
    tags_here = has_tags(export.root)
    if tags_here:
        used = used_types(export)
        for type_id in sorted(set(export.types) - used):
            findings.append({"area": "UDTs", "what": type_id, "status": "unused",
                             "note": "No instance in this release uses it, directly, as a parent, or nested."})
    texts = [text for top in tag_tree(export.root) for text in _strings(top)]
    texts += [text for node in export.types.values() for text in _strings(node)]
    for device in export.devices:
        mentioned = any(device["name"] in text for text in texts)
        looks_sim = bool(re.search(r"(^|[^a-z])sim", (device["name"] + " " + device["driver"] + " " + device["description"]).lower()))
        if not mentioned or looks_sim:
            findings.append({"area": "Device connections", "what": device["name"], "status": "unused" if not mentioned else "simulator?",
                             "note": f"Driver {device['driver'] or 'unknown'}" + ("; no tag in this release names it" if not mentioned else "")
                             + ("; its name or driver says simulator" if looks_sim else "") + "."})
    if export.users:
        for user in export.users:
            findings.append({"area": "Users", "what": f"{user['username']} ({user['source']})", "status": "review",
                             "note": "Roles: " + (", ".join(user["roles"]) or "none") + ". A site artifact should carry only the agreed admin user."})
    for file_name, data in export.raw.items():
        for issue in find_secrets(file_name.rsplit("/", 1)[-1], data):
            findings.append({"area": "Secrets", "what": file_name, "status": "secret", "note": issue.message})
    issues = [issue for issue in validate_types(export.root, export.types) if issue.code in RELEASE_CODES]
    for issue in issues:
        findings.append({"area": "Checks", "what": issue.where, "status": issue.code, "note": issue.message, "severity": issue.severity})
    counts: dict[str, int] = {}
    for item in findings:
        counts[item["area"]] = counts.get(item["area"], 0) + 1
    notes = []
    if not tags_here:
        notes.append("This file has no tags, only UDT definitions, so it cannot say which UDTs are unused.")
    if export.kind != "backup":
        notes.append("Device connections and users are only in a gateway backup.")
    return {"name": export.name, "summary": export.summary(), "counts": counts, "findings": findings, "notes": notes,
            "devices": export.devices, "csv": _csv(findings, ["area", "what", "status", "note"])}
