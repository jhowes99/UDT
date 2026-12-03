"""Read-only deployment planning.

The current state is a tag export the engineer takes from the target gateway
(UDT definitions and tags). This module never connects to a gateway. It
compares that export with a verified package and classifies every change:
create, update, preserve, remove_proposed, conflict, blocked, unverified.
Nothing is ever removed automatically. remove_proposed is advice.

The plan id is a SHA-256 over the plan content and the current-state
checksum. An approval names one plan id. Before any apply, the current state
is read again: a different checksum is drift, and the plan is void. There is
no apply step in this repository.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from dcstudio.ignition import ancestors, export_node, index_types, load_document, parse_node
from dcstudio.package import verify_package

CREATE = "create"
UPDATE = "update"
PRESERVE = "preserve"
REMOVE_PROPOSED = "remove_proposed"
CONFLICT = "conflict"
BLOCKED = "blocked"
UNVERIFIED = "unverified"

RISK = {CREATE: "low", PRESERVE: "none", UPDATE: "medium", REMOVE_PROPOSED: "high", CONFLICT: "high", BLOCKED: "high", UNVERIFIED: "medium"}

APPLY_STATUS = {"status": "blocked", "reason": "No gateway apply step exists. Import by hand in a sandbox first and record the result."}


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def current_state_checksum(current_udts: Path, current_tags: Path) -> str:
    parts = [json.loads(path.read_text(encoding="utf-8")) for path in (current_udts, current_tags)]
    return _sha(_canonical(parts))


def _instances(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}

    def walk(nodes: list[dict[str, Any]], folders: list[str]) -> None:
        for node in nodes:
            if node.get("tagType") == "Folder":
                walk(node.get("tags", []), [*folders, node["name"]])
            elif node.get("tagType") == "UdtInstance":
                found["/".join([*folders, node["name"]])] = node

    tags = document.get("tags", document if isinstance(document, list) else [])
    walk(tags, [])
    return found


def _type_order(types: dict[str, Any], ids: list[str]) -> list[str]:
    return sorted(ids, key=lambda type_id: (len(ancestors(types, type_id)), type_id))


def create_plan(package_dir: Path, current_udts: Path, current_tags: Path, created_at: str = "") -> dict[str, Any]:
    integrity = verify_package(package_dir)
    manifest = json.loads((package_dir / "manifest.json").read_text(encoding="utf-8")) if (package_dir / "manifest.json").is_file() else {}
    blocked_reasons: list[str] = []
    if not integrity["ok"]:
        blocked_reasons.append("Package integrity check failed: " + " ".join(integrity["problems"]))
    if not manifest.get("productionReady"):
        blocked_reasons.append("Package is not production ready.")

    changes: list[dict[str, Any]] = []
    if integrity["ok"]:
        desired_doc = load_document(package_dir / "udts.json")
        desired_types = index_types(desired_doc)
        current_types = index_types(load_document(current_udts))
        for type_id in _type_order(desired_types, list(desired_types)):
            desired = export_node(desired_types[type_id])
            parent = desired_types[type_id].type_id
            if parent and parent not in desired_types and parent not in current_types:
                changes.append({"kind": "udt", "path": type_id, "change": BLOCKED, "detail": f"Parent {parent} is in neither the package nor the gateway."})
            elif type_id not in current_types:
                changes.append({"kind": "udt", "path": type_id, "change": CREATE})
            elif export_node(current_types[type_id]) == desired:
                changes.append({"kind": "udt", "path": type_id, "change": PRESERVE})
            else:
                changes.append({"kind": "udt", "path": type_id, "change": UPDATE, "detail": "Definition differs. Every instance of this type changes with it."})

        desired_instances = _instances(json.loads((package_dir / "tags.json").read_text(encoding="utf-8")))
        current_instances = _instances(json.loads(current_tags.read_text(encoding="utf-8")))
        managed_folders = {path.rsplit("/", 1)[0] if "/" in path else "" for path in desired_instances}
        for path in sorted(desired_instances):
            desired = desired_instances[path]
            current = current_instances.get(path)
            if current is None:
                changes.append({"kind": "instance", "path": path, "change": CREATE})
            elif current.get("typeId") != desired.get("typeId"):
                changes.append(
                    {"kind": "instance", "path": path, "change": CONFLICT, "detail": f"Gateway instance is {current.get('typeId')}. Package wants {desired.get('typeId')}. An instance's type cannot be changed in place."}
                )
            elif export_node(parse_node(current)) == export_node(parse_node(desired)):
                changes.append({"kind": "instance", "path": path, "change": PRESERVE})
            else:
                changes.append({"kind": "instance", "path": path, "change": UPDATE, "detail": "Parameters or overrides differ."})
        for path in sorted(set(current_instances) - set(desired_instances)):
            folder = path.rsplit("/", 1)[0] if "/" in path else ""
            if folder in managed_folders:
                changes.append({"kind": "instance", "path": path, "change": REMOVE_PROPOSED, "detail": "On the gateway, not in the package. It will not be removed automatically."})

    if not manifest.get("gatewayVerification") or manifest["gatewayVerification"].get("status") != "verified":
        for change in changes:
            if change["change"] in {CREATE, UPDATE}:
                change["verification"] = UNVERIFIED
    for change in changes:
        change["risk"] = RISK[change["change"]]

    approvals = [f"{c['change']} {c['kind']} {c['path']}" for c in changes if c["change"] in {UPDATE, REMOVE_PROPOSED, CONFLICT}]
    if any(c["change"] in {CONFLICT, BLOCKED} for c in changes):
        blocked_reasons.append("Resolve conflict and blocked changes before approval.")
    body = {
        "packageId": manifest.get("packageId"),
        "siteId": manifest.get("siteId"),
        "target": manifest.get("target"),
        "currentStateChecksum": current_state_checksum(current_udts, current_tags),
        "changes": changes,
        "order": [f"{c['kind']} {c['path']}" for c in changes if c["kind"] == "udt" and c["change"] in {CREATE, UPDATE}]
        + [f"{c['kind']} {c['path']}" for c in changes if c["kind"] == "instance" and c["change"] in {CREATE, UPDATE}],
        "requiredApprovals": approvals,
        "blockedReasons": blocked_reasons,
        "verification": [
            "Export the changed types and instances from the gateway after import.",
            "Compare that export with the package. Every create and update must match.",
        ],
        "rollbackPrerequisites": [
            "Export every type and instance marked update from the gateway before import, and keep it with the plan.",
            "Take a gateway backup.",
        ],
    }
    return {"format": "dcstudio-plan/1", "planId": _sha(_canonical(body)), "createdAt": created_at, **body, "apply": dict(APPLY_STATUS)}


def check_plan(plan: dict[str, Any], current_udts: Path, current_tags: Path, approval: dict[str, Any] | None = None) -> dict[str, Any]:
    problems: list[str] = []
    body = {key: value for key, value in plan.items() if key not in {"format", "planId", "createdAt", "apply"}}
    if _sha(_canonical(body)) != plan.get("planId"):
        problems.append("Plan content does not match its planId. It was edited after it was created.")
    now = current_state_checksum(current_udts, current_tags)
    if now != plan.get("currentStateChecksum"):
        problems.append("Drift: the gateway export differs from the one the plan was made from. Make a new plan.")
    if plan.get("blockedReasons"):
        problems.extend(plan["blockedReasons"])
    if approval is None:
        problems.append("No approval record.")
    elif approval.get("planId") != plan.get("planId"):
        problems.append("The approval names a different plan.")
    elif not str(approval.get("approvedBy", "")).strip():
        problems.append("The approval has no approver reference.")
    return {"planId": plan.get("planId"), "approvable": not problems, "problems": problems, "apply": dict(APPLY_STATUS)}
