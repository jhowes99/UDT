"""UDT instances from a device list (CSV or Excel).

One row is one device. Columns:

    Name    the instance tag name, for example UPS_A1          (required)
    UDT     the UDT it is made from, full id or a unique name  (required)
    Folder  where the tag goes, for example Site1/Hall A        (optional)
    any other column is a UDT parameter, for example DeviceName or Room

Empty cells are not written, so the UDT default stays in charge. A column that
is not a parameter of the row's UDT is an error, so a typo cannot silently do
nothing. The output is an Ignition tag export the Designer can import.
"""

from __future__ import annotations

import copy
import csv
import io
import json
import re
import zipfile
from typing import Any
from xml.etree import ElementTree

from dcstudio.addresses import is_address
from dcstudio.gateway import GatewayError, SandboxGateway, _compare
from dcstudio.ignition import IgnitionNode, effective_node, export_node, filter_document, needed_types, parameter_keys

MAX_ROWS = 5000
NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9 _\-()]*$")
VERIFY_FOLDER = "_StudioVerify"
FIXED = {"name": "Name", "udt": "UDT", "type": "UDT", "folder": "Folder"}
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


class BulkError(ValueError):
    pass


def read_table(data: bytes, name: str) -> list[dict[str, str]]:
    """Rows as dictionaries keyed by the header row."""

    if name.lower().endswith(".xlsx"):
        rows = _xlsx_rows(data)
    elif name.lower().endswith(".xls"):
        raise BulkError("Old .xls files are not supported. In Excel use File, Save As, and pick .xlsx or CSV.")
    else:
        text = data.decode("utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.reader(io.StringIO(text), dialect))
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if not rows:
        raise BulkError(f"{name} is empty.")
    header = [cell.strip() for cell in rows[0]]
    if len(rows) - 1 > MAX_ROWS:
        raise BulkError(f"{name} has {len(rows) - 1} rows. The limit is {MAX_ROWS}; split the list.")
    return [{header[i]: (row[i].strip() if i < len(row) else "") for i in range(len(header)) if header[i]} for row in rows[1:]]


def _xlsx_rows(data: bytes) -> list[list[str]]:
    try:
        book = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise BulkError("This is not an .xlsx file.") from exc
    names = set(book.namelist())
    shared: list[str] = []
    if "xl/sharedStrings.xml" in names:
        root = ElementTree.fromstring(book.read("xl/sharedStrings.xml"))
        shared = ["".join(t.text or "" for t in item.iter(f"{{{NS['m']}}}t")) for item in root.findall("m:si", NS)]
    sheet = _first_sheet(book, names)
    root = ElementTree.fromstring(book.read(sheet))
    rows: list[list[str]] = []
    for row in root.iter(f"{{{NS['m']}}}row"):
        cells: dict[int, str] = {}
        for cell in row.findall("m:c", NS):
            column = _column(cell.get("r", ""))
            kind = cell.get("t")
            value = cell.find("m:v", NS)
            if kind == "s" and value is not None:
                text = shared[int(value.text or 0)]
            elif kind == "inlineStr":
                text = "".join(t.text or "" for t in cell.iter(f"{{{NS['m']}}}t"))
            else:
                text = value.text if value is not None and value.text else ""
                if re.fullmatch(r"-?\d+\.0", text):
                    text = text[:-2]
            cells[column] = text
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return rows


def _first_sheet(book: zipfile.ZipFile, names: set[str]) -> str:
    try:
        workbook = ElementTree.fromstring(book.read("xl/workbook.xml"))
        first = workbook.find("m:sheets/m:sheet", NS)
        rels = ElementTree.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels if r.get("Id") == first.get(REL))
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        if path in names:
            return path
    except (KeyError, StopIteration, AttributeError, ElementTree.ParseError):
        pass
    sheets = sorted(name for name in names if name.startswith("xl/worksheets/sheet"))
    if not sheets:
        raise BulkError("The workbook has no sheets.")
    return sheets[0]


def _column(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref or "A")
    number = 0
    for char in letters.group(0) if letters else "A":
        number = number * 26 + ord(char) - 64
    return number - 1


def plan_instances(rows: list[dict[str, str]], types: dict[str, IgnitionNode]) -> dict[str, Any]:
    """Check every row and build the tag export. Errors leave the row out."""

    leaf_index: dict[str, list[str]] = {}
    for type_id in types:
        leaf_index.setdefault(type_id.split("/")[-1].lower(), []).append(type_id)
    issues: list[dict[str, Any]] = []
    root: dict[str, Any] = {"name": "", "tagType": "Folder", "tags": []}
    seen: set[str] = set()
    used_types: set[str] = set()
    made = 0
    for number, row in enumerate(rows, start=2):
        fixed = {FIXED[key.lower()]: value for key, value in row.items() if key.lower() in FIXED}
        name = fixed.get("Name", "")
        wanted = fixed.get("UDT", "")
        folder = "/".join(part.strip() for part in fixed.get("Folder", "").replace("\\", "/").split("/") if part.strip())

        def problem(severity: str, message: str) -> None:
            issues.append({"row": number, "name": name, "severity": severity, "message": message})

        if not name:
            problem("error", "Name is empty.")
            continue
        if not NAME_RE.match(name):
            problem("error", f"Name {name!r} has characters Ignition tag names do not allow. Use letters, numbers, spaces, _ - ( ).")
            continue
        type_id = wanted if wanted in types else None
        if type_id is None:
            matches = leaf_index.get(wanted.lower(), [])
            if len(matches) == 1:
                type_id = matches[0]
            elif len(matches) > 1:
                problem("error", f"UDT {wanted!r} matches more than one type: {', '.join(matches)}. Use the full id.")
                continue
            else:
                problem("error", f"UDT {wanted!r} is not in the open UDT list." if wanted else "UDT is empty.")
                continue
        path = f"{folder}/{name}" if folder else name
        if path.lower() in seen:
            problem("error", f"{path} appears twice.")
            continue
        seen.add(path.lower())

        declared = parameter_keys(effective_node(types, type_id))
        parameters: dict[str, Any] = {}
        bad = False
        for column, value in row.items():
            if not column or column.lower() in FIXED or value == "":
                continue
            if column not in declared:
                close = next((key for key in declared if key.lower() == column.lower()), None)
                problem("error", f"Column {column!r} is not a parameter of {type_id.split('/')[-1]}." + (f" Did you mean {close}?" if close else ""))
                bad = True
                continue
            spec = declared[column] if isinstance(declared[column], dict) else {}
            parameters[column] = {"dataType": spec.get("dataType", "String"), "value": value}
        if bad:
            continue
        empty = [key for key, spec in declared.items() if key not in parameters and not (isinstance(spec, dict) and spec.get("value") not in (None, ""))]
        if "DeviceName" in empty:
            problem("warning", "DeviceName is empty, so device tags on this instance have no connection to read from.")
        addresses = [key for key in empty if is_address(key)]
        if addresses:
            problem("warning", f"{len(addresses)} device address(es) are empty, for example {addresses[0]}. Use an OEM child UDT that fills them.")

        node: dict[str, Any] = {"name": name, "tagType": "UdtInstance", "typeId": type_id}
        if parameters:
            node["parameters"] = parameters
        parent = root
        for part in folder.split("/") if folder else []:
            child = next((tag for tag in parent["tags"] if tag["name"] == part and tag["tagType"] == "Folder"), None)
            if child is None:
                child = {"name": part, "tagType": "Folder", "tags": []}
                parent["tags"].append(child)
            parent = child
        parent["tags"].append(node)
        used_types.add(type_id)
        made += 1
    errors = sum(1 for issue in issues if issue["severity"] == "error")
    return {
        "tags": {"tags": root["tags"]},
        "instanceCount": made,
        "rowCount": len(rows),
        "errors": errors,
        "warnings": len(issues) - errors,
        "issues": issues,
        "types": sorted(used_types),
    }


def sandbox_check(plan: dict[str, Any], workspace_root: IgnitionNode, types: dict[str, IgnitionNode], gateway: SandboxGateway, provider: str = "default") -> dict[str, Any]:
    """Import the UDTs and instances under _StudioVerify in the sandbox and compare what Ignition kept."""

    if not plan["instanceCount"]:
        return {"status": "skipped", "summary": "No instances to check."}
    try:
        state = gateway.status()
        if state != "RUNNING":
            return {"status": "skipped", "summary": f"The sandbox is {state or 'not answering'}."}
        udts = export_node(filter_document(workspace_root, set(needed_types(types, plan["types"]))))
        prefixed_types = _prefix_types(udts)
        instances = _prefix_instances(copy.deepcopy(plan["tags"]))
        first = gateway.import_tags(provider, json.dumps(prefixed_types).encode("utf-8"), "Overwrite")
        second = gateway.import_tags(provider, json.dumps(instances).encode("utf-8"), "Overwrite")
        export = gateway.export_tags(provider)
    except GatewayError as exc:
        return {"status": "skipped", "summary": f"Could not reach the sandbox: {exc}"}
    failures = (first.get("failures") or []) + (second.get("failures") or [])
    mine = instances["tags"][0]
    theirs = next((node for node in export.get("tags", []) if node.get("name") == VERIFY_FOLDER and node.get("tagType") == "Folder"), None)
    differences: list[dict[str, Any]] = []
    if theirs is None:
        differences.append({"path": VERIFY_FOLDER, "kind": "missing"})
    else:
        _compare(mine, theirs, VERIFY_FOLDER, False, differences)
        differences = [d for d in differences if d["kind"] != "unexpected" or "." in d["path"].split("/")[-1]]
    ok = not failures and not differences
    return {
        "status": "pass" if ok else "fail",
        "summary": f"Sandbox accepted {second.get('successCount', 0)} tag node(s), {second.get('failureCount', 0)} failed, "
        f"{len(differences)} difference(s) on read back." + (" Ignition kept every instance as built." if ok else ""),
        "details": failures[:50] + differences[:200],
    }


def _prefix_types(udts: dict[str, Any]) -> dict[str, Any]:
    copied = copy.deepcopy(udts)

    def walk(node: dict[str, Any]) -> None:
        if node.get("tagType") in {"UdtType", "UdtInstance"} and isinstance(node.get("typeId"), str) and node["typeId"] and not node["typeId"].startswith("{"):
            node["typeId"] = f"{VERIFY_FOLDER}/{node['typeId']}"
        for child in node.get("tags", []) or []:
            walk(child)

    types_root = next((node for node in copied.get("tags", []) if node.get("name") == "_types_"), {"tags": copied.get("tags", [])})
    for child in types_root.get("tags", []):
        walk(child)
    return {"name": "_types_", "tagType": "Folder", "tags": [{"name": VERIFY_FOLDER, "tagType": "Folder", "tags": types_root.get("tags", [])}]}


def _prefix_instances(tags: dict[str, Any]) -> dict[str, Any]:
    def walk(node: dict[str, Any]) -> None:
        if node.get("tagType") == "UdtInstance":
            node["typeId"] = f"{VERIFY_FOLDER}/{node['typeId']}"
        for child in node.get("tags", []) or []:
            walk(child)

    for child in tags.get("tags", []):
        walk(child)
    return {"tags": [{"name": VERIFY_FOLDER, "tagType": "Folder", "tags": tags.get("tags", [])}]}


TEMPLATE_HELP = "Name,UDT,Folder,DeviceName,Site,Building,Room,AssetTag\n"


def template_for(type_id: str, types: dict[str, IgnitionNode]) -> str:
    """A CSV header for one UDT: the fixed columns plus every parameter it declares."""

    declared = parameter_keys(effective_node(types, type_id))
    columns = ["Name", "UDT", "Folder", *declared]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerow(["EXAMPLE_1", type_id, "Site/Building/Room", *("" for _ in declared)])
    return buffer.getvalue()
