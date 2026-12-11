"""Pull-request review of changed tag exports. Reads files and git only; never contacts a gateway.

For every Ignition tag export (.json) that a branch adds, changes, renames or deletes, compared
with the point where it left the base branch:

- the full validation (the Issues tab), where an error or a blocking issue fails the check;
- the clean-release check (unused UDTs, secrets, the release rules), for a person to look at;
- a field-by-field compare with the base version, so a reviewer reads what changed, not JSON.

It writes summary.md, results.json and one CSV per check into the output folder. The summary is
also appended to $GITHUB_STEP_SUMMARY when that is set. It approves nothing: a pass means the
checks that ran found no error, not that the change is ready for production.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dcstudio import release
from dcstudio.validation import BLOCKING, ERROR, summary, validate_types

DEFAULT_EXCLUDE = ("tests/fixtures/*",)
MAX_ROWS = 25


@dataclass
class Change:
    path: str
    status: str  # added, changed, renamed, deleted
    head: bytes | None
    base: bytes | None
    old_path: str = ""


def looks_like_tag_export(data: bytes) -> bool:
    """True for the shapes Ignition writes: a tag list, or an object with tags or a tagType."""

    try:
        document = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    if isinstance(document, list):
        return bool(document) and all(isinstance(item, dict) and "tagType" in item for item in document)
    return isinstance(document, dict) and ("tagType" in document or isinstance(document.get("tags"), list))


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True).stdout


def _show(repo: Path, ref: str, path: str) -> bytes | None:
    result = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=repo, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def changes_from_git(repo: Path, base: str, exclude: tuple[str, ...] = DEFAULT_EXCLUDE) -> tuple[str, list[Change]]:
    """Changed .json files between the merge base of base and HEAD, and HEAD."""

    merge_base = _git(repo, "merge-base", base, "HEAD").decode().strip()
    listing = _git(repo, "diff", "--name-status", "-M", "--diff-filter=AMRD", merge_base, "HEAD", "--", "*.json").decode("utf-8")
    changes = []
    for line in listing.splitlines():
        parts = line.split("\t")
        code, path, old = parts[0][0], parts[-1], parts[1] if parts[0].startswith("R") else parts[-1]
        if any(fnmatch.fnmatch(path, pattern) for pattern in exclude):
            continue
        status = {"A": "added", "M": "changed", "R": "renamed", "D": "deleted"}[code]
        head = None if code == "D" else _show(repo, "HEAD", path)
        base_data = None if code == "A" else _show(repo, merge_base, old)
        changes.append(Change(path=path, status=status, head=head, base=base_data, old_path=old if code == "R" else ""))
    return merge_base, changes


def _slug(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", path).strip("_")


def review_change(change: Change) -> dict[str, Any] | None:
    """The checks for one file, or None when it is not a tag export."""

    data = change.head if change.head is not None else change.base
    if data is None or not looks_like_tag_export(data):
        return None
    name = change.path.rsplit("/", 1)[-1]
    out: dict[str, Any] = {"path": change.path, "status": change.status, "oldPath": change.old_path}
    if change.head is None:
        out.update(result="review", note="Deleted. Check nothing still uses these UDTs.")
        return out
    try:
        head = release.load_export(change.head, name)
    except release.ReleaseError as exc:
        out.update(result="fail", note=f"Not a readable tag export: {exc}")
        return out
    issues = validate_types(head.root, head.types)
    counts = summary(issues)
    out["validation"] = {"counts": counts, "issues": [issue.as_dict() for issue in issues if issue.severity in {ERROR, BLOCKING}]}
    clean = release.clean_check(head)
    out["clean"] = {"counts": clean["counts"], "findings": clean["findings"], "notes": clean["notes"], "csv": clean["csv"]}
    secrets = [item for item in clean["findings"] if item["status"] == "secret"]
    if change.base is not None and looks_like_tag_export(change.base):
        try:
            compared = release.compare(release.load_export(change.base, name), head)
            out["compare"] = {"counts": compared["counts"], "rows": compared["rows"], "csv": compared["csv"]}
        except release.ReleaseError as exc:
            out["compare"] = {"error": f"The base version could not be read: {exc}"}
    failed = counts[ERROR] or counts[BLOCKING] or secrets
    to_look_at = clean["findings"] or counts["warning"]
    out["result"] = "fail" if failed else "review" if to_look_at else "pass"
    return out


def review(changes: list[Change], strict: bool = False) -> dict[str, Any]:
    files = [result for result in (review_change(change) for change in changes) if result]
    failed = any(item["result"] == "fail" for item in files) or (strict and any(item["result"] == "review" for item in files))
    return {"files": files, "skipped": [c.path for c in changes if c.path not in {f["path"] for f in files}],
            "strict": strict, "failed": failed}


def _cell(value: Any) -> str:
    text = "" if value is None else value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text.replace("|", "\\|").replace("\n", " ")
    return text if len(text) <= 120 else text[:117] + "..."


def _table(rows: list[dict[str, Any]], keys: list[str], total: int) -> list[str]:
    lines = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    lines += ["| " + " | ".join(_cell(row.get(key)) for key in keys) + " |" for row in rows[:MAX_ROWS]]
    if total > MAX_ROWS:
        lines.append(f"\n{total - MAX_ROWS} more in the CSV in the udt-review artifact.")
    return lines


ICON = {"pass": "Pass", "review": "Look at", "fail": "Fail"}


def markdown(report: dict[str, Any], base: str = "") -> str:
    files = report["files"]
    lines = ["## UDT review", ""]
    if not files:
        lines += ["No tag export changed in this pull request.", ""]
    else:
        lines += [f"Compared with `{base[:12]}`, where this branch left the base branch." if base else "", "",
                  "| File | Change | Result | Errors | Warnings | To look at | Fields changed |", "|---|---|---|---|---|---|---|"]
        for item in files:
            v = item.get("validation", {}).get("counts", {})
            changed = sum(n for k, n in item.get("compare", {}).get("counts", {}).items() if k != "same")
            lines.append(f"| `{item['path']}` | {item['status']} | **{ICON[item['result']]}** | "
                         f"{v.get(ERROR, 0) + v.get(BLOCKING, 0) if v else ''} | {v.get('warning', '') if v else ''} | "
                         f"{len(item.get('clean', {}).get('findings', []))} | {changed if 'compare' in item else ''} |")
        for item in files:
            lines += ["", f"### `{item['path']}`", ""]
            if item.get("note"):
                lines += [item["note"], ""]
            issues = item.get("validation", {}).get("issues", [])
            if issues:
                lines += ["**Errors** (these fail the check):", ""] + _table(issues, ["severity", "code", "where", "message"], len(issues)) + [""]
            findings = item.get("clean", {}).get("findings", [])
            if findings:
                lines += ["**To look at** (each is a question, not a verdict):", ""] + _table(findings, ["area", "what", "status", "note"], len(findings)) + [""]
            compare = item.get("compare", {})
            if compare.get("error"):
                lines += [compare["error"], ""]
            elif compare.get("rows"):
                lines += ["**What changed** (A is the base branch, B is this branch):", ""] + _table(compare["rows"], ["kind", "where", "what", "a", "b", "status"], len(compare["rows"])) + [""]
            elif "compare" in item:
                lines += ["No parameter, member source, data type, address, nested UDT or instance parameter changed.", ""]
            if "compare" in item:
                lines += ["_The compare covers parameters, members (source, data type, address, nested UDT) and instance parameters. "
                          "Tooltips, alarms, history and other properties are in the git diff._", ""]
    if report["skipped"]:
        skipped = report["skipped"]
        lines += ["", f"{len(skipped)} changed JSON file(s) are not tag exports and were not checked: "
                  + ", ".join(f"`{p}`" for p in skipped[:5]) + (f" and {len(skipped) - 5} more." if len(skipped) > 5 else "."), ""]
    lines += ["", "Files only: nothing here ran against a gateway. Sandbox results are in the evidence package from "
              "Verify & build, if the author attached it. A pass approves nothing and signs off no address."]
    return "\n".join(lines).replace("\n\n\n", "\n\n") + "\n"


def write(report: dict[str, Any], out_dir: Path, base: str = "") -> str:
    out_dir.mkdir(parents=True, exist_ok=True)
    for item in report["files"]:
        for key in ("clean", "compare"):
            csv = item.get(key, {}).pop("csv", None)
            if csv:
                (out_dir / f"{_slug(item['path'])}.{key}.csv").write_text(csv, encoding="utf-8")
    text = markdown(report, base)
    (out_dir / "summary.md").write_text(text, encoding="utf-8")
    (out_dir / "results.json").write_text(json.dumps({"base": base, **report}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as handle:
            handle.write(text)
    return text
