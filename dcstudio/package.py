"""Deployment packages with checksums.

A package is a folder: `udts.json` (definitions), `tags.json` (instances),
`site.json`, `validation.json`, and `manifest.json`. The package id is the
SHA-256 of the sorted resource list and resource hashes, so the same inputs
always give the same id. The manifest's creation time is not part of it.

A blocking issue or a secret-looking value refuses the build. An error still
builds, but the package is marked not production ready. Gateway steps are
always marked blocked here: no package from this tool has been imported into
an Ignition 8.3.6 sandbox yet.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from dcstudio.ignition import IgnitionNode, export_node, filter_document, needed_types
from dcstudio.instances import instance_document
from dcstudio.sites import SitePlan
from dcstudio.validation import BLOCKING, Issue, blocks_production, summary

FORMAT = "dcstudio-package/1"
IGNITION_TARGET = "8.3.6"
MANIFEST = "manifest.json"
RESOURCES = ("udts.json", "tags.json", "site.json", "validation.json")

_SECRET = re.compile(
    r"""(?ix)
    "(?P<key>[^"]*(password|passwd|secret|token|api[_-]?key|private[_-]?key)[^"]*)"\s*:\s*"[^"]+"
    | (?P<pem>-----BEGIN[ A-Z]*PRIVATE\ KEY-----)
    """
)


class PackageRefused(Exception):
    def __init__(self, issues: list[Issue]):
        super().__init__("; ".join(issue.message for issue in issues))
        self.issues = issues


def _dump(value: Any) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def package_id(hashes: dict[str, str]) -> str:
    listing = "".join(f"{name}\t{hashes[name]}\n" for name in sorted(hashes))
    return sha256(listing.encode("utf-8"))


def find_secrets(name: str, data: bytes) -> list[Issue]:
    """Report where a secret-looking value is. Never repeat the value itself."""

    text = data.decode("utf-8", errors="replace")
    issues = []
    for match in _SECRET.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        what = f"key {match.group('key')!r}" if match.group("key") else "a private key block"
        issues.append(Issue(BLOCKING, "secret", f"{name} line {line} has a value under {what}. Use a secret reference.", name))
    return issues


def build_package(
    out_dir: Path,
    plan: SitePlan,
    site: dict[str, Any],
    document: IgnitionNode,
    types: dict[str, IgnitionNode],
    extra_issues: list[Issue] | None = None,
    created_at: str = "",
    source_revision: str = "",
) -> dict[str, Any]:
    issues = [*plan.issues, *(extra_issues or [])]
    blocking = [issue for issue in issues if issue.severity == BLOCKING]
    if blocking:
        raise PackageRefused(blocking)

    used = sorted({item.type_id for item in plan.equipment})
    keep = set(needed_types(types, used))
    resources = {
        "udts.json": _dump(export_node(filter_document(document, keep))),
        "tags.json": _dump(instance_document(plan)),
        "site.json": _dump(site),
        "validation.json": _dump({"summary": summary(issues), "issues": [issue.as_dict() for issue in issues]}),
    }
    secrets = [issue for name, data in resources.items() for issue in find_secrets(name, data)]
    if secrets:
        raise PackageRefused(secrets)

    hashes = {name: sha256(data) for name, data in resources.items()}
    production_ready = not blocks_production(issues) and not plan.synthetic
    manifest = {
        "format": FORMAT,
        "packageId": package_id(hashes),
        "siteId": plan.site_id,
        "version": str(site.get("version", "0.0.0")),
        "createdAt": created_at,
        "sourceRevision": source_revision,
        "target": {"ignition": IGNITION_TARGET, "edition": plan.target, "tagProvider": plan.tag_provider},
        "synthetic": plan.synthetic,
        "approvalStatus": "draft",
        "productionReady": production_ready,
        "validation": summary(issues),
        "resources": [{"path": name, "sha256": hashes[name], "bytes": len(resources[name])} for name in sorted(resources)],
        "dependencies": {
            "udtTypes": sorted(keep),
            "libraryVersions": dict(sorted(plan.library_versions.items())),
        },
        "installSteps": [
            {
                "step": 1,
                "action": f"Import udts.json into the [{plan.tag_provider}] provider's _types_ folder before any instance.",
                "collisionPolicy": "Abort",
                "note": "Do not use Overwrite on a UDT definition: it removes members that are not in the file.",
                "status": "blocked",
            },
            {
                "step": 2,
                "action": f"Import tags.json into the [{plan.tag_provider}] provider root.",
                "collisionPolicy": "Abort",
                "status": "blocked",
            },
        ],
        "rollbackSteps": [
            {"action": "Delete the instances listed in tags.json, then the types this package added. Keep types that existed before.", "status": "blocked"},
        ],
        "gatewayVerification": {
            "status": "blocked",
            "reason": f"No Ignition {IGNITION_TARGET} sandbox has imported this package.",
        },
        "knownLimitations": [
            "Perspective views are not generated.",
            "Writable members must be read-only or carry restricted writePermissions before production.",
            "Manufacturer mappings in the shipped library are unverified examples.",
        ],
    }
    if plan.synthetic:
        manifest["knownLimitations"].insert(0, "Built from a synthetic site. Not for any real building.")

    out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in resources.items():
        (out_dir / name).write_bytes(data)
    (out_dir / MANIFEST).write_bytes(_dump(manifest))
    return manifest


def verify_package(directory: Path) -> dict[str, Any]:
    manifest_path = directory / MANIFEST
    if not manifest_path.is_file():
        return {"ok": False, "problems": ["manifest.json is missing."]}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    problems: list[str] = []
    listed = {item["path"]: item["sha256"] for item in manifest.get("resources", [])}
    actual: dict[str, str] = {}
    for name, expected in listed.items():
        path = directory / name
        if not path.is_file():
            problems.append(f"{name} is missing.")
            continue
        actual[name] = sha256(path.read_bytes())
        if actual[name] != expected:
            problems.append(f"{name} was modified. Expected sha256 {expected}, found {actual[name]}.")
    present = {path.name for path in directory.iterdir() if path.is_file()} - {MANIFEST}
    for name in sorted(present - set(listed)):
        problems.append(f"{name} is not in the manifest.")
    if package_id(listed) != manifest.get("packageId"):
        problems.append("packageId does not match the resource list in the manifest.")
    return {"ok": not problems, "packageId": manifest.get("packageId"), "problems": problems}
