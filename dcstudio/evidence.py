"""Versioned engineering snapshots and the evidence written by every build.

Snapshots are new files. A later build never overwrites an older snapshot or
an older evidence run. Nothing here is an approval, and nothing is pushed.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from dcstudio.diff import diff_documents
from dcstudio.ignition import IgnitionNode, ancestors, index_types, members_of, parse_document
from dcstudio.validation import BLOCKING, ERROR, WARNING, validate_types

FORMAT = "dcstudio-engineering/1"
NOT_VERIFIED = "not_verified"
VALIDATION_FAILED = "validation_failed"
REVIEW_REQUIRED = "review_required"
LOCALLY_VERIFIED = "locally_verified"
READY_FOR_QA = "ready_for_qa"
STATES = {
    NOT_VERIFIED: "Not verified",
    VALIDATION_FAILED: "Validation failed",
    REVIEW_REQUIRED: "Review required",
    LOCALLY_VERIFIED: "Locally verified",
    READY_FOR_QA: "Ready for QA",
}
SEVERITY = {BLOCKING: "Error", ERROR: "Error", WARNING: "Warning", "info": "Information"}
CATEGORY = {
    "inheritance-cycle": "dependency",
    "missing-type": "dependency",
    "undeclared-parameter": "reference",
    "opc-path-missing": "address",
    "data-type": "reference",
    "parameter-type": "reference",
    "value-source": "reference",
    "history-unsupported": "reference",
    "alarm-unsupported": "reference",
}
DRIFT_KINDS = {"dataType", "opcItemPath", "sourceTagPath", "expression", "alarms", "historyEnabled", "historicalDeadband", "engUnit", "scaleMode"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canonical(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def checksum(document: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(document).encode("utf-8")).hexdigest()


def git_metadata(root: Path) -> dict[str, str]:
    """Commit and branch when git can say them. Unknown otherwise. Never a secret."""

    def read(*args: str) -> str | None:
        try:
            done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if done.returncode != 0:
            return None
        return done.stdout.strip() or None

    commit = read("rev-parse", "HEAD")
    branch = read("rev-parse", "--abbrev-ref", "HEAD")
    return {
        "commit": commit or "unknown",
        "branch": branch or "unknown",
        "status": "recorded" if commit else "unknown",
    }


def local_state(report: dict[str, Any]) -> str:
    """Map a build report onto a local verification state. This is not QA and not a release approval."""

    checks = report.get("checks") or []
    by_id = {item.get("id"): item.get("status") for item in checks}
    if by_id.get("structure") == "fail" or by_id.get("rules") == "fail":
        return VALIDATION_FAILED
    if any(item.get("status") in {"fail", "warn", "skipped"} for item in checks):
        return REVIEW_REQUIRED
    if report.get("readyForTest") and report.get("productionReady"):
        return READY_FOR_QA
    if report.get("readyForTest"):
        return LOCALLY_VERIFIED
    return NOT_VERIFIED


def inventory(document: dict[str, Any]) -> dict[str, Any]:
    """What this document actually contains. It is not a claim about Central."""

    root = parse_document(document)
    types = index_types(root)
    rows = []
    for type_id, node in sorted(types.items()):
        members = [member for member in members_of(node) if member.tag_type == "AtomicTag"]
        rows.append({
            "id": type_id,
            "name": node.name,
            "type": "udt",
            "parent": node.type_id or None,
            "memberCount": len(members),
            "protocols": [name for name in ("Modbus", "BACnet", "SNMP", "MQTT") if name in type_id],
            "hasExpression": any(member.value_source == "expr" for member in members),
            "hasReference": any(member.value_source == "reference" for member in members),
            "hasAlarm": any(member.props.get("alarms") for member in members),
            "hasHistory": any(member.props.get("historyEnabled") for member in members),
            "approvalStatus": "unknown",
            "verification": NOT_VERIFIED,
        })
    return {
        "scope": "This inventory is only the document that was imported or opened. It is not the whole of Central.",
        "typeCount": len(rows),
        "resources": rows,
    }


def findings_for(document: dict[str, Any], report: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Actionable findings. Missing information is unknown, not a confirmed failure."""

    root = parse_document(document)
    types = index_types(root)
    found: list[dict[str, Any]] = []

    def add(severity: str, category: str, code: str, where: str, description: str, why: str, action: str, status: str) -> None:
        found.append({
            "id": f"{category}:{code}:{where or 'document'}",
            "resource": where.split("/")[0] if where else "",
            "path": where,
            "resourceType": "udt",
            "category": category,
            "severity": severity,
            "description": description,
            "why": why,
            "action": action,
            "status": status,
        })

    for issue in validate_types(root, types, "standard"):
        add(
            SEVERITY.get(issue.severity, "Information"),
            CATEGORY.get(issue.code, "verification"),
            issue.code,
            issue.where,
            issue.message,
            "Ignition cannot import or resolve this as it stands." if issue.severity in {ERROR, BLOCKING} else "A person should look at this before treating the UDT as finished.",
            "Open the resource and fix the named item. The studio does not change it for you.",
            "failed" if issue.severity in {ERROR, BLOCKING} else "warning",
        )
    if report is not None:
        sandbox = next((item for item in report.get("checks") or [] if item.get("id") == "sandbox"), None)
        if sandbox is None or sandbox.get("status") in {None, "skipped"}:
            add("Information", "verification", "sandbox-not-run", "", "The sandbox did not check this document.", "A unit test or a studio check is not an Ignition import.", "Run Verify & build while the sandbox gateway is up.", "untested")
        elif sandbox.get("status") == "fail":
            add("Error", "verification", "sandbox-failed", "", sandbox.get("summary") or "The sandbox did not keep the UDTs unchanged.", "Ignition changed or rejected something the studio sent.", "Read the sandbox details and fix the UDT. Do not treat the build as locally verified.", "failed")
        for match in next((item.get("details") or [] for item in report.get("checks") or [] if item.get("id") == "equipment"), []):
            if isinstance(match, dict) and not match.get("productionExportAllowed"):
                add("Information", "equipment", "approval-unknown", str(match.get("type") or ""), "Approval status is unknown or the UDT is not an exact match to an approved definition.", "The studio never approves a definition. Unknown is not a failure.", "A named person reviews the definition when they are ready.", "unknown")
    add("Information", "faceplate", "faceplate-not-in-build", "", "This build did not verify Perspective faceplates.", "A UDT build does not prove a view. Dynamic bindings cannot be declared valid from the UDT alone.", "Use Export > Perspective faceplates when you want the view checked in the sandbox.", "unsupported")
    return found


def impact(types: dict[str, IgnitionNode], type_id: str) -> dict[str, Any]:
    """Known relationships inside this document only."""

    if type_id not in types:
        return {"type": type_id, "status": "unknown", "reason": "That UDT is not in the imported document.", "direct": [], "indirect": []}
    direct = sorted(name for name, node in types.items() if node.type_id == type_id)
    indirect: list[str] = []
    seen = set(direct)
    pending = list(direct)
    while pending:
        current = pending.pop(0)
        for name, node in types.items():
            if node.type_id == current and name not in seen:
                seen.add(name)
                indirect.append(name)
                pending.append(name)
    parents = ancestors(types, type_id)
    return {
        "type": type_id,
        "status": "known",
        "scope": "Only UDTs in this document. Faceplates and instances that were not imported are not listed.",
        "parent": types[type_id].type_id or None,
        "ancestors": parents,
        "directChildren": direct,
        "indirectChildren": sorted(indirect),
        "inferred": False,
    }


def _member_names(node: IgnitionNode) -> set[str]:
    return {member.path for member in members_of(node) if member.tag_type == "AtomicTag"}


def reuse_suggestions(types: dict[str, IgnitionNode], query: str, limit: int = 8) -> list[dict[str, Any]]:
    """Deterministic search. A similar name is a suggestion, not a match."""

    text = query.strip().lower()
    if not text:
        return []
    rows = []
    for type_id, node in types.items():
        names = _member_names(node)
        blob = f"{type_id} {node.name} {node.type_id}".lower()
        exact = text == type_id.lower() or text == node.name.lower()
        contains = text in blob or any(text in path.lower() for path in names)
        score = 1.0 if exact else (0.6 if contains else 0.0)
        if score:
            rows.append({
                "type": type_id,
                "suggestion": "Existing definition available." if exact else "Similar equipment definition available.",
                "parent": node.type_id or None,
                "score": score,
                "inferred": not exact,
            })
    rows.sort(key=lambda item: (-item["score"], item["type"]))
    if rows and rows[0]["score"] == 1.0 and rows[0].get("parent"):
        rows.insert(1, {"type": rows[0]["parent"], "suggestion": "Existing parent UDT may be reusable.", "parent": None, "score": 0.9, "inferred": True})
    if rows and rows[0]["score"] == 1.0:
        base = _member_names(types[rows[0]["type"]])
        seen = {item["type"] for item in rows}
        for type_id, node in types.items():
            if type_id in seen:
                continue
            other = _member_names(node)
            if not base or not other:
                continue
            overlap = len(base & other) / len(base | other)
            if overlap >= 0.5:
                rows.append({"type": type_id, "suggestion": "Similar equipment definition available.", "parent": node.type_id or None, "score": overlap, "inferred": True})
    if not rows:
        return [{"type": None, "suggestion": "No matching resource found in the imported inventory.", "inferred": False, "score": 0}]
    return rows[:limit]


def classify_change(change: dict[str, Any]) -> str:
    what = str(change.get("what") or "")
    kind = change.get("kind") or ""
    if kind in {"type-added", "member-added", "parameter-added"}:
        return "expected difference"
    field = what.split(" ")[-1] if what else ""
    if field in {"documentation"} or kind == "type-property" and what == "documentation":
        return "expected difference"
    if field in DRIFT_KINDS or kind in {"parent", "member-removed", "parameter-removed", "type-removed"}:
        return "potential drift"
    return "unexplained difference"


def compare_documents(before: IgnitionNode, after: IgnitionNode) -> dict[str, Any]:
    changes = []
    for change in diff_documents(before, after):
        item = dict(change)
        item["classification"] = classify_change(change)
        item["inferred"] = False
        changes.append(item)
    return {
        "changes": changes,
        "counts": {name: sum(1 for item in changes if item["classification"] == name) for name in ("expected difference", "potential drift", "unexplained difference")},
        "note": "A difference is not a defect. Site-specific differences can be intentional. Nothing was changed by this comparison.",
    }


def regress(previous: dict[str, Any] | None, current: list[dict[str, Any]]) -> dict[str, Any]:
    before = {item.get("id"): item.get("status") for item in (previous or {}).get("checks") or []}
    after = {item.get("id"): item.get("status") for item in current}
    return {
        "baseline": (previous or {}).get("id") or None,
        "suite": FORMAT,
        "newlyFailing": sorted(key for key, status in after.items() if status == "fail" and before.get(key) not in {None, "fail"}),
        "newlyPassing": sorted(key for key, status in after.items() if status == "pass" and before.get(key) == "fail"),
        "newChecks": sorted(key for key in after if key not in before),
        "removedChecks": sorted(key for key in before if key not in after),
        "unchanged": sorted(key for key in after if key in before and before[key] == after[key]),
    }


class EngineeringStore:
    def __init__(self, root: Path):
        self.root = root
        self.snapshots = root / "snapshots"
        self.runs = root / "runs"
        self.snapshots.mkdir(parents=True, exist_ok=True)
        self.runs.mkdir(parents=True, exist_ok=True)

    def save_snapshot(self, document: dict[str, Any], *, source: str, role: str, git: dict[str, str] | None = None) -> dict[str, Any]:
        parsed = parse_document(document)
        index_types(parsed)
        digest = checksum(document)
        stamp = _now()
        snapshot_id = f"{stamp.replace(':', '').replace('-', '')}-{digest[:8]}"
        path = self.snapshots / f"{snapshot_id}.json"
        if path.exists():
            raise FileExistsError(f"Snapshot {snapshot_id} already exists and was not overwritten.")
        body = {
            "format": FORMAT,
            "id": snapshot_id,
            "role": role,
            "createdAt": stamp,
            "source": source or "unknown",
            "checksum": digest,
            "git": git or {"commit": "unknown", "branch": "unknown", "status": "unknown"},
            "inventory": inventory(document),
            "document": document,
        }
        path.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return {key: body[key] for key in ("format", "id", "role", "createdAt", "source", "checksum", "git")}

    def list_snapshots(self) -> list[dict[str, Any]]:
        rows = []
        for path in sorted(self.snapshots.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            rows.append({key: data.get(key) for key in ("id", "role", "createdAt", "source", "checksum", "git")})
        return rows

    def load_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        path = self.snapshots / f"{Path(snapshot_id).name}.json"
        if not path.is_file():
            raise FileNotFoundError(f"No snapshot {snapshot_id}.")
        return json.loads(path.read_text(encoding="utf-8"))

    def latest(self, role: str) -> dict[str, Any] | None:
        matches = [item for item in self.list_snapshots() if item.get("role") == role]
        if not matches:
            return None
        return self.load_snapshot(str(matches[-1]["id"]))

    def record_run(self, summary: dict[str, Any]) -> None:
        path = self.runs / f"{summary['id']}.json"
        if path.exists():
            raise FileExistsError(f"Evidence run {summary['id']} already exists and was not overwritten.")
        path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def list_runs(self) -> list[dict[str, Any]]:
        rows = []
        for path in sorted(self.runs.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            rows.append({key: data.get(key) for key in ("id", "builtAt", "state", "stateLabel", "typeCount", "checksum", "git", "folder")})
        return rows


def _junit(checks: list[dict[str, Any]]) -> str:
    failures = sum(1 for item in checks if item.get("status") == "fail")
    lines = [f'<testsuite name="udt-studio" tests="{len(checks)}" failures="{failures}">']
    for item in checks:
        name = escape(str(item.get("id") or "check"))
        lines.append(f'  <testcase classname="dcstudio.build" name="{name}">')
        if item.get("status") == "fail":
            lines.append(f'    <failure message="{escape(str(item.get("summary") or ""))}"/>')
        elif item.get("status") in {"skipped", "warn"}:
            lines.append(f'    <skipped message="{escape(str(item.get("summary") or item.get("status")))}"/>')
        lines.append("  </testcase>")
    lines.append("</testsuite>")
    return "\n".join(lines) + "\n"


def _summary_md(report: dict[str, Any], state: str, findings: list[dict[str, Any]], regression: dict[str, Any]) -> str:
    counts = {"Error": 0, "Warning": 0, "Information": 0}
    for item in findings:
        counts[item["severity"]] = counts.get(item["severity"], 0) + 1
    lines = [
        "# Verification summary",
        "",
        f"State: {STATES[state]}",
        "",
        "This is a local check. It is not formal QA, Central acceptance, or a release approval.",
        "",
        f"UDTs in this run: {report.get('typeCount', 0)}",
        f"Checksum: {report.get('sha256', 'unknown')}",
        "",
        "## Checks",
        "",
    ]
    for item in report.get("checks") or []:
        lines.append(f"- {item.get('title')}: {item.get('status')}. {item.get('summary')}")
    lines += [
        "",
        "## Findings",
        "",
        f"Errors {counts['Error']}, warnings {counts['Warning']}, information {counts['Information']}.",
        "",
        "## Regression",
        "",
        f"Newly failing: {', '.join(regression['newlyFailing']) or 'none'}.",
        f"Newly passing: {', '.join(regression['newlyPassing']) or 'none'}.",
        "",
    ]
    return "\n".join(lines)


def write_evidence(
    report: dict[str, Any],
    document: dict[str, Any],
    folder: Path,
    store: EngineeringStore,
    *,
    source: str,
    git: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Write the evidence package for one build, including a failed build. Returns a small summary."""

    git = git or {"commit": "unknown", "branch": "unknown", "status": "unknown"}
    state = local_state(report)
    found = findings_for(document, report)
    listed = inventory(document)
    for row in listed["resources"]:
        if any((item["path"] == row["id"] or item["path"].startswith(row["id"] + "/")) and item["status"] == "failed" for item in found):
            row["verification"] = VALIDATION_FAILED
        elif state == LOCALLY_VERIFIED:
            row["verification"] = LOCALLY_VERIFIED
        else:
            row["verification"] = state
    baseline = store.latest("baseline")
    if baseline is None:
        differences = {"status": "unknown", "reason": "No baseline snapshot has been saved. Nothing was compared, and nothing was changed.", "changes": []}
    else:
        differences = compare_documents(parse_document(baseline["document"]), parse_document(document))
        differences["baseline"] = baseline["id"]
        differences["status"] = "compared"
    previous = None
    runs = store.list_runs()
    if runs:
        previous = json.loads((store.runs / f"{runs[-1]['id']}.json").read_text(encoding="utf-8"))
    regression = regress(previous, report.get("checks") or [])
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "source-baseline.json": {"source": source or "unknown", "checksum": checksum(document), "git": git, "baseline": None if baseline is None else baseline["id"], "role": "candidate"},
        "resource-inventory.json": listed,
        "resource-differences.json": differences,
        "dependency-report.json": {"types": [impact(index_types(parse_document(document)), row["id"]) for row in listed["resources"][:200]]},
        "engineering-findings.json": {"findings": found},
        "test-results.json": {"checks": report.get("checks") or [], "state": state, "stateLabel": STATES[state]},
        "address-validation.json": next((item for item in report.get("checks") or [] if item.get("id") == "addresses"), {"status": "unsupported", "reason": "This build has no address check."}),
        "faceplate-validation.json": {"status": "unsupported", "reason": "A UDT build does not verify faceplate views. Export faceplates to check them in the sandbox."},
        "regression-results.json": regression,
        "sandbox-results.json": next((item for item in report.get("checks") or [] if item.get("id") == "sandbox"), {"status": "skipped", "reason": "No sandbox check was recorded."}),
    }
    written: dict[str, str] = {}
    for name, payload in files.items():
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        (folder / name).write_text(text, encoding="utf-8")
        written[name] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    junit = _junit(report.get("checks") or [])
    (folder / "junit.xml").write_text(junit, encoding="utf-8")
    written["junit.xml"] = hashlib.sha256(junit.encode("utf-8")).hexdigest()
    summary = _summary_md(report, state, found, regression)
    (folder / "summary.md").write_text(summary, encoding="utf-8")
    written["summary.md"] = hashlib.sha256(summary.encode("utf-8")).hexdigest()
    checksum_text = "".join(f"{digest}  {name}\n" for name, digest in sorted(written.items()))
    (folder / "checksums.sha256").write_text(checksum_text, encoding="utf-8")
    run_id = folder.name
    manifest = {
        "format": FORMAT,
        "id": run_id,
        "builtAt": report.get("builtAt"),
        "state": state,
        "stateLabel": STATES[state],
        "typeCount": report.get("typeCount"),
        "checksum": checksum(document),
        "git": git,
        "source": source or "unknown",
        "files": sorted([*written, "checksums.sha256"]),
        "folder": str(folder),
        "publishing": {
            "status": "not_published",
            "reason": "Evidence stays on this PC. The studio does not push. A person can attach the exported zip to a pull request.",
        },
        "checks": [{"id": item.get("id"), "status": item.get("status"), "summary": item.get("summary")} for item in report.get("checks") or []],
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    store.record_run(manifest)
    return manifest


def export_zip(folder: Path) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix in {".json", ".md", ".xml"} or path.name == "checksums.sha256":
                archive.write(path, arcname=path.name)
    return buffer.getvalue()
