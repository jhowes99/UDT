"""Verify UDTs and build files ready for a Designer import.

Checks run in order: structure, Ignition rules, device addresses, equipment
match, and a round trip through the local sandbox gateway. The sandbox copy goes
into a studio-owned folder, _types_/_StudioVerify, so nothing else in the
sandbox is touched. A build that passes is ready to test in a gateway. It is
production-ready only when every address is verified and every type matches an
approved equipment definition, and that is decided by people, not by this file.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from dcstudio.addresses import AddressBook, unverified_addresses
from dcstudio.equipment import EquipmentDefinition
from dcstudio.gateway import GatewayError, SandboxGateway, _compare
from dcstudio.ignition import effective_node, index_types, members_of, parameter_keys, parse_document
from dcstudio.match import match_type
from dcstudio.standards import check as check_standards
from dcstudio.validation import ERROR, BLOCKING, WARNING, parameter_refs, validate_types

FORMAT = "dcstudio-udt-build/1"
VERIFY_FOLDER = "_StudioVerify"
STRUCTURE_CODES = {"inheritance-cycle", "missing-type"}
NOTE = (
    "Ready for test means the studio checks passed and the local sandbox gateway accepted the UDTs unchanged. "
    "It is not an approval. Production needs verified addresses and an approved equipment match."
)


def verify_and_build(
    document: dict[str, Any],
    definitions: list[EquipmentDefinition],
    out_dir: Path,
    built_at: str,
    gateway: SandboxGateway | None = None,
    provider: str = "default",
    label: str = "udts",
    addresses: AddressBook | None = None,
    standards: dict[str, Any] | None = None,
) -> dict[str, Any]:
    root = parse_document(document)
    types = index_types(root)
    issues = validate_types(root, types, "standard") + check_standards(types, standards)
    checks: list[dict[str, Any]] = []

    structure = [issue for issue in issues if issue.code in STRUCTURE_CODES]
    checks.append(_check(
        "structure", "Structure",
        "fail" if structure else "pass",
        "Every parent and nested UDT is present, and nothing inherits in a loop." if not structure else f"{len(structure)} structural problem(s).",
        [issue.as_dict() for issue in structure],
    ))

    rules = [issue for issue in issues if issue.code not in STRUCTURE_CODES]
    errors = [issue for issue in rules if issue.severity in {ERROR, BLOCKING}]
    warnings = [issue for issue in rules if issue.severity == WARNING]
    checks.append(_check(
        "rules", "Ignition 8.3 rules",
        "fail" if errors else ("warn" if warnings else "pass"),
        f"{len(errors)} error(s), {len(warnings)} warning(s): data types, value sources, parameters, write access, history, alarms.",
        [issue.as_dict() for issue in errors + warnings],
    ))

    unfilled, unverified = _addresses(types)
    unsigned = unverified_addresses(types, addresses)
    checks.append(_check(
        "addresses", "Device addresses",
        "warn" if unfilled or unverified or unsigned else "pass",
        (f"{len(unfilled)} address parameter(s) have no default and must be filled per instance or in an OEM child. " if unfilled else "")
        + (f"{len(unverified)} member(s) came from a document and are marked UNVERIFIED. " if unverified else "")
        + (f"{len(unsigned)} filled address(es) have no named sign-off at their current value." if unsigned else "")
        or "Every device member has a filled-in address, and every address is signed off.",
        [{"where": where, "parameters": names} for where, names in unfilled[:200]]
        + [{"where": where, "unverified": True} for where in unverified[:200]]
        + unsigned[:200],
    ))

    matches = []
    for type_id in types:
        result = match_type(type_id, effective_node(types, type_id), definitions).as_dict() if definitions else None
        matches.append({
            "type": type_id,
            "classification": result["classification"] if result else "no-library",
            "definition": result["definitionId"] if result else None,
            "reasons": result["reasons"] if result else ["No equipment definitions are loaded."],
            "productionExportAllowed": bool(result and result["productionExportAllowed"]),
        })
    approved = [item for item in matches if item["productionExportAllowed"]]
    checks.append(_check(
        "equipment", "Equipment match",
        "pass" if approved and len(approved) == len(matches) else "warn",
        f"{len(approved)} of {len(matches)} UDT(s) match an approved equipment definition exactly.",
        matches,
    ))

    sandbox = _sandbox(document, types, gateway, provider)
    checks.append(sandbox)

    studio_ok = all(check["status"] != "fail" for check in checks[:2])
    ready_for_test = studio_ok and sandbox["status"] == "pass"
    production_ready = ready_for_test and not unfilled and not unverified and not unsigned and bool(approved) and len(approved) == len(matches)

    out_dir.mkdir(parents=True, exist_ok=True)
    udts_text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    udts_name = f"{label}.json"
    report = {
        "format": FORMAT,
        "builtAt": built_at,
        "udtFile": udts_name,
        "sha256": hashlib.sha256(udts_text.encode("utf-8")).hexdigest(),
        "typeCount": len(types),
        "types": list(types),
        "checks": checks,
        "studioChecksPassed": studio_ok,
        "sandboxPassed": {"pass": True, "fail": False}.get(sandbox["status"]),
        "readyForTest": ready_for_test,
        "productionReady": production_ready,
        "note": NOTE,
    }
    if studio_ok:
        (out_dir / udts_name).write_text(udts_text, encoding="utf-8")
    else:
        report["udtFile"] = None
    (out_dir / "verification.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report["folder"] = str(out_dir)
    return report


def _check(check_id: str, title: str, status: str, summary: str, details: list[Any]) -> dict[str, Any]:
    return {"id": check_id, "title": title, "status": status, "summary": summary, "details": details}


def _addresses(types: dict) -> tuple[list[tuple[str, list[str]]], list[str]]:
    unfilled: list[tuple[str, list[str]]] = []
    unverified: list[str] = []
    for type_id in types:
        node = types[type_id]
        effective = effective_node(types, type_id)
        defaults = parameter_keys(effective)
        own = {member.path for member in members_of(node)}
        for member in members_of(effective):
            if member.path not in own or member.tag_type != "AtomicTag":
                continue
            where = f"{type_id}/{member.path}"
            if "UNVERIFIED" in str(member.props.get("documentation", "")):
                unverified.append(where)
            if member.value_source not in {"opc", "reference"}:
                continue
            target = member.props.get("opcItemPath") if member.value_source == "opc" else member.props.get("sourceTagPath")
            empty = sorted(name for name in parameter_refs(target) if isinstance(defaults.get(name), dict) and not defaults[name].get("value"))
            address_params = [name for name in empty if name not in {"DeviceName", "SpGroup", "SpEdgeNode", "SpDevice"}]
            if address_params:
                unfilled.append((where, address_params))
    return unfilled, unverified


def _prefixed(document: dict[str, Any]) -> dict[str, Any]:
    copied = copy.deepcopy(document)

    def walk(node: dict[str, Any]) -> None:
        if node.get("tagType") in {"UdtType", "UdtInstance"}:
            type_id = node.get("typeId")
            if isinstance(type_id, str) and type_id and not type_id.startswith("{"):
                node["typeId"] = f"{VERIFY_FOLDER}/{type_id}"
        for child in node.get("tags", []) or []:
            walk(child)

    for child in copied.get("tags", []):
        walk(child)
    return {"name": "_types_", "tagType": "Folder", "tags": [{"name": VERIFY_FOLDER, "tagType": "Folder", "tags": copied.get("tags", [])}]}


def _dict_types(nodes: list[dict[str, Any]], prefix: str = "") -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for node in nodes:
        path = f"{prefix}/{node.get('name')}" if prefix else str(node.get("name"))
        if node.get("tagType") == "UdtType":
            found[path] = node
        elif node.get("tagType") == "Folder":
            found.update(_dict_types(node.get("tags", []) or [], path))
    return found


def _sandbox(document: dict[str, Any], types: dict, gateway: SandboxGateway | None, provider: str) -> dict[str, Any]:
    title = "Sandbox round trip"
    if gateway is None:
        return _check("sandbox", title, "skipped", "No sandbox gateway was given, so Ignition itself has not checked these UDTs.", [])
    try:
        state = gateway.status()
        if state != "RUNNING":
            return _check("sandbox", title, "skipped", f"The sandbox is {state or 'not answering'}. Start it with sandbox/docker-compose.yml.", [])
        result = gateway.import_tags(provider, json.dumps(_prefixed(document)).encode("utf-8"), "Overwrite")
        export = gateway.export_tags(provider)
    except GatewayError as exc:
        return _check("sandbox", title, "skipped", f"Could not reach the sandbox: {exc}", [])
    failures = result.get("failures", []) or []
    type_root = next((node for node in export.get("tags", []) if node.get("name") == "_types_"), {"tags": []})
    verify_root = next((node for node in type_root.get("tags", []) or [] if node.get("name") == VERIFY_FOLDER), {"tags": []})
    theirs = _dict_types(verify_root.get("tags", []) or [])
    ours = _dict_types(_prefixed(document)["tags"][0]["tags"])
    differences: list[dict[str, Any]] = []
    for type_id, node in ours.items():
        if type_id not in theirs:
            differences.append({"path": type_id, "kind": "missing"})
        else:
            _compare(node, theirs[type_id], type_id, True, differences)
    ok = not failures and not differences and result.get("failureCount", 0) == 0
    return _check(
        "sandbox", title, "pass" if ok else "fail",
        f"Imported into the sandbox gateway ({result.get('successCount', 0)} node(s) accepted, {result.get('failureCount', 0)} failed) "
        f"and read back: {len(differences)} difference(s)." + (" Ignition kept every UDT as built." if ok else ""),
        failures[:50] + differences[:200],
    )
