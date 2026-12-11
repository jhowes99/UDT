"""The daily status: what happened in Forge, and what is on each gateway, as a summary only.

Claude Code (and any person) reads work/status/latest.md to know the state of things without asking
anyone. It is built from:

- this repository: branch, commit, commits since the last status, uncommitted files;
- the Test bench results and the evidence builds under work/;
- each gateway that is set up (the sandbox, and Dev and QA once each has an address and its own key),
  read only: UDT definitions compared with the library, how many instances use each UDT, device and
  OPC connections by type and health, and how many Perspective projects and views exist.

**Summaries only, by decision (11 December 2026).** The status holds counts and UDT type ids (folder
paths under _types_ plus the name). It never holds tag or instance names, device or connection names,
project names, addresses, user names or values. Raw gateway exports are read in memory and never
written to disk. The gateway calls are the read-only ones in SandboxGateway: status, providers,
tag export, resource lists, project names and project export.
"""

from __future__ import annotations

import io
import json
import subprocess
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from dcstudio.drift import VERIFY_FOLDER, drift
from dcstudio.gateway import GatewayError, SandboxGateway
from dcstudio.ignition import IgnitionNode, index_types
from dcstudio.perspective import MODULE as PERSPECTIVE
from dcstudio.sim import DEVICES, OPC_CONNECTIONS

FORMAT = "forge-daily-status/1"
NOTE = ("Summary only: counts and UDT type ids. No tag, device, connection or project names, no addresses, no values. "
        "A gateway difference is something to look at, not an error, and nothing here approves anything.")
LIST_LIMIT = 40  # UDT ids listed per heading; the rest are counted


# --- The repository and work/ ------------------------------------------------------------------

def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def repository(root: Path, since_commit: str | None) -> dict[str, Any]:
    head = _git(root, "rev-parse", "--short", "HEAD")
    log_range = [f"{since_commit}..HEAD"] if since_commit and _git(root, "cat-file", "-e", since_commit) is not None else ["-15"]
    log = _git(root, "log", "--format=%h %ad %s", "--date=short", *log_range) or ""
    status = _git(root, "status", "--porcelain") or ""
    return {
        "branch": _git(root, "rev-parse", "--abbrev-ref", "HEAD") or "unknown",
        "commit": head or "unknown",
        "commitsSince": since_commit if log_range[0] != "-15" else None,
        "commits": [line for line in log.splitlines() if line][:50],
        "uncommitted": len([line for line in status.splitlines() if line]),
    }


def test_bench(latest: dict[str, dict[str, Any]]) -> dict[str, Any]:
    counts: Counter = Counter()
    failing = []
    newest = ""
    for target, checks in latest.items():
        for check, result in checks.items():
            status = str(result.get("status") or "unknown")
            counts[(check, status)] += 1
            newest = max(newest, str(result.get("startedAt") or ""))
            if status == "fail":
                failing.append(f"{check}: {target or '(whole library)'}")
    by_check: dict[str, dict[str, int]] = {}
    for (check, status), n in sorted(counts.items()):
        by_check.setdefault(check, {})[status] = n
    return {"byCheck": by_check, "failing": sorted(failing), "newest": newest or None}


def builds(runs: list[dict[str, Any]], keep: int = 5) -> list[dict[str, Any]]:
    return [{k: run.get(k) for k in ("id", "builtAt", "stateLabel", "typeCount")} | {"commit": (run.get("git") or {}).get("commit", "unknown")[:7]}
            for run in sorted(runs, key=lambda r: str(r.get("builtAt") or ""))[-keep:]]


# --- One gateway, read only --------------------------------------------------------------------

def _walk(nodes: list[dict[str, Any]], in_types: bool, instances: Counter, definitions: list[int]) -> None:
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        kind = node.get("tagType")
        if in_types and kind == "UdtType":
            definitions[0] += 1
        elif not in_types and kind == "UdtInstance":
            instances[str(node.get("typeId") or "unknown")] += 1
        if kind != "UdtInstance":
            _walk(node.get("tags") or [], in_types, instances, definitions)


def provider_summary(export: dict[str, Any], library: IgnitionNode) -> dict[str, Any]:
    """UDTs and instances in one tag provider's export, and how its UDTs differ from the library."""
    top = export.get("tags") or []
    types = [n for n in top if isinstance(n, dict) and n.get("name") == "_types_"]
    definitions = [0]
    for folder in types:
        _walk([c for c in folder.get("tags") or [] if c.get("name") != VERIFY_FOLDER], True, Counter(), definitions)
    instances: Counter = Counter()
    _walk([n for n in top if isinstance(n, dict) and n.get("name") not in ("_types_", VERIFY_FOLDER)], False, instances, [0])
    for type_id in [t for t in instances if t.startswith(VERIFY_FOLDER + "/")]:
        del instances[type_id]  # Forge's own test instances
    if not definitions[0]:
        return {"udtDefinitions": 0, "instances": sum(instances.values()), "instancesByType": dict(instances.most_common()),
                "differentFromLibrary": [], "onlyOnGateway": [], "notOnGateway": 0, "changeCounts": {}, "changedProperties": {}}
    found = drift(export, library)
    properties = Counter(str(change.get("what") or "").split()[-1] for change in found["changes"] if change.get("what"))
    return {
        "udtDefinitions": definitions[0],
        "instances": sum(instances.values()),
        "instancesByType": dict(instances.most_common()),
        "differentFromLibrary": found["changedTypes"],
        "onlyOnGateway": found["onlyOnGateway"],
        "notOnGateway": len(found["notOnGateway"]),
        "changeCounts": found["summary"],
        "changedProperties": dict(properties.most_common(8)),
    }


def _resources(gateway: SandboxGateway, resource: str) -> dict[str, Any]:
    items = gateway.resources(resource)
    by_type = Counter(str(((item.get("config") or {}).get("profile") or {}).get("type") or "unknown") for item in items)
    healthy = sum(1 for item in items if ((((item.get("healthchecks") or {}).get("status") or {}).get("result") or {}).get("healthy")))
    return {"count": len(items), "enabled": sum(1 for item in items if item.get("enabled", True)), "healthy": healthy, "byType": dict(by_type.most_common())}


def _views(archive: bytes) -> int:
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        return sum(1 for name in zipped.namelist() if name.startswith(f"{PERSPECTIVE}/views/") and name.endswith("/view.json"))


def gateway_summary(name: str, label: str, gateway: SandboxGateway, library: IgnitionNode) -> dict[str, Any]:
    """Everything the status says about one gateway. Each part that fails says why, and the rest still runs."""
    out: dict[str, Any] = {"name": name, "label": label, "state": "read", "problems": []}

    def part(key: str, read: Callable[[], Any]) -> None:
        try:
            out[key] = read()
        except (GatewayError, OSError, ValueError, zipfile.BadZipFile) as exc:
            out["problems"].append(f"{key}: {exc}")

    part("gateway", lambda: {"status": gateway.status() or "unknown"})
    part("providers", lambda: {provider: provider_summary(gateway.export_tags(provider), library) for provider in gateway.providers()})
    part("devices", lambda: _resources(gateway, DEVICES))
    part("opcConnections", lambda: _resources(gateway, OPC_CONNECTIONS))

    def projects() -> dict[str, Any]:
        names = gateway.project_names()
        views = 0
        for project in names:
            views += _views(gateway.export_project(project))
        return {"count": len(names), "perspectiveViews": views}

    part("projects", projects)
    parts = ("gateway", "providers", "devices", "opcConnections", "projects")
    if not any(key in out for key in parts):
        out["state"] = "unreachable"
    elif out["problems"]:
        out["state"] = "partly read"
    return out


# --- The whole status --------------------------------------------------------------------------

def build(*, root: Path, library: IgnitionNode, latest_bench: dict[str, dict[str, Any]], runs: list[dict[str, Any]],
          gateways: list[tuple[str, str, Callable[[], SandboxGateway]]], not_set_up: list[dict[str, str]],
          previous: dict[str, Any] | None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    read = []
    for name, label, connect in gateways:
        try:
            read.append(gateway_summary(name, label, connect(), library))
        except GatewayError as exc:
            read.append({"name": name, "label": label, "state": "unreachable", "problems": [str(exc)]})
    return {
        "format": FORMAT,
        "builtAt": now.isoformat(timespec="seconds"),
        "note": NOTE,
        "library": {"udts": len(index_types(library))},
        "repository": repository(root, ((previous or {}).get("repository") or {}).get("commit")),
        "testBench": test_bench(latest_bench),
        "builds": builds(runs),
        "gateways": read + [{"name": item["name"], "label": item["label"], "state": "not set up", "problems": [item["reason"]]} for item in not_set_up],
    }


def _ids(items: list[str]) -> str:
    shown = ", ".join(f"`{item}`" for item in items[:LIST_LIMIT])
    return shown + (f" and {len(items) - LIST_LIMIT} more" if len(items) > LIST_LIMIT else "")


def markdown(status: dict[str, Any], previous: dict[str, Any] | None = None) -> str:
    repo, bench = status["repository"], status["testBench"]
    lines = [f"# Forge daily status, {status['builtAt'][:10]}", "", f"Built {status['builtAt']}. {status['note']}", "",
             "## Repository", "",
             f"- Branch `{repo['branch']}` at `{repo['commit']}`; {repo['uncommitted']} uncommitted file(s).",
             f"- {'Commits since ' + repo['commitsSince'] if repo['commitsSince'] else 'Latest commits'}:"]
    lines += [f"  - {c}" for c in repo["commits"]] or ["  - none"]
    lines += ["", "## Test bench", ""]
    if not bench["byCheck"]:
        lines.append("- No results yet.")
    for check, counts in bench["byCheck"].items():
        lines.append(f"- {check}: " + ", ".join(f"{n} {s}" for s, n in counts.items()))
    if bench["failing"]:
        lines.append("- Failing: " + "; ".join(bench["failing"][:LIST_LIMIT]))
    if bench["newest"]:
        lines.append(f"- Newest result: {bench['newest']}")
    lines += ["", "## Latest Verify & build evidence", ""]
    lines += [f"- {b['builtAt']}: {b['stateLabel']}, {b['typeCount']} UDT(s), commit `{b['commit']}`" for b in status["builds"]] or ["- None yet."]
    before = {g["name"]: g for g in (previous or {}).get("gateways", [])}
    lines += ["", f"## Gateways (library: {status['library']['udts']} UDTs)", ""]
    for gw in status["gateways"]:
        lines += [f"### {gw['label']}: {gw['state']}", ""]
        if gw.get("gateway"):
            lines.append(f"- Gateway state: {gw['gateway']['status']}")
        for provider, p in (gw.get("providers") or {}).items():
            old = (((before.get(gw["name"]) or {}).get("providers") or {}).get(provider) or {})
            delta = lambda key: (f" (was {old[key]})" if key in old and old[key] != p[key] else "")
            lines.append(f"- Provider `{provider}`: {p['udtDefinitions']} UDT definition(s){delta('udtDefinitions')}, {p['instances']} instance(s){delta('instances')}.")
            if p["differentFromLibrary"]:
                lines.append(f"  - Differ from the library ({len(p['differentFromLibrary'])}): {_ids(p['differentFromLibrary'])}")
                if p.get("changedProperties"):
                    lines.append("  - What differs, by property: " + ", ".join(f"{k} {n}" for k, n in p["changedProperties"].items()))
            if p["onlyOnGateway"]:
                lines.append(f"  - Only on this gateway ({len(p['onlyOnGateway'])}): {_ids(p['onlyOnGateway'])}")
            if p["notOnGateway"]:
                lines.append(f"  - Library UDTs not on this gateway: {p['notOnGateway']}")
            if p["instancesByType"]:
                top = list(p["instancesByType"].items())[:10]
                lines.append("  - Most-used UDTs: " + ", ".join(f"`{t}` {n}" for t, n in top))
        for key, label in (("devices", "Devices"), ("opcConnections", "OPC connections")):
            if gw.get(key):
                r = gw[key]
                lines.append(f"- {label}: {r['count']} ({r['enabled']} enabled, {r['healthy']} healthy). By type: " + (", ".join(f"{t} {n}" for t, n in r["byType"].items()) or "none"))
        if gw.get("projects"):
            lines.append(f"- Projects: {gw['projects']['count']}, with {gw['projects']['perspectiveViews']} Perspective view(s).")
        for problem in gw.get("problems") or []:
            lines.append(f"- Not read: {problem}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write(folder: Path, status: dict[str, Any], previous: dict[str, Any] | None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    day = status["builtAt"][:10]
    text = markdown(status, previous)
    (folder / f"{day}.json").write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (folder / f"{day}.md").write_text(text, encoding="utf-8")
    (folder / "latest.md").write_text(text, encoding="utf-8")
    (folder / "latest.json").write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return folder / "latest.md"


def load_previous(folder: Path) -> dict[str, Any] | None:
    try:
        return json.loads((folder / "latest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
