"""Command line for the engineering studio. Only `sandbox verify` contacts a
gateway, and only one on this machine.

    dcstudio types    path\\to\\udts.json
    dcstudio match    path\\to\\udts.json
    dcstudio export   path\\to\\udts.json --out file.json
    dcstudio validate path\\to\\udts.json [--target edge]
    dcstudio site check   site.json --udts udts.json
    dcstudio site compare a.json b.json --udts udts.json
    dcstudio instances site.json --udts udts.json --out tags.json
    dcstudio simulate  scenario.json [--faceplate]
    dcstudio faceplate faceplate.ups.standard --udts udts.json --type UPS/UPS_Standard
    dcstudio package build  site.json --udts udts.json --out folder
    dcstudio package verify folder
    dcstudio central pull equipment --mock examples\\central-mock --cache work\\cache [--full]
    dcstudio cache status  work\\cache
    dcstudio cache restore work\\cache
    dcstudio plan create package-folder --current-udts gw-udts.json --current-tags gw-tags.json --out plan.json
    dcstudio plan check  plan.json --current-udts gw-udts.json --current-tags gw-tags.json [--approval approval.json]
    dcstudio sandbox verify package-folder [--url http://127.0.0.1:18088] [--out report.json]
    dcstudio extract   manual.pdf [--out points.json]
    dcstudio release check    release.gwbk|export.json [--provider default] [--json]
    dcstudio release compare  a.gwbk b.gwbk [--rename RSB-02=RSB-01] [--csv out.csv]
    dcstudio release alarms   a.gwbk [b.gwbk] [--csv out.csv]
    dcstudio release points   export.json --type Folder/UDT --list points.xlsx [--sheet Points] [--offset 0] [--csv out.csv]
    dcstudio release parents  export.json --table parents.xlsx [--sheet name] [--csv out.csv]
    dcstudio review --base origin/main [--out udt-review] [--strict]   (changed tag exports on this branch)
    dcstudio status [--out work/status] [--no-gateways]   (daily summary for people and Claude Code; read only)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from dcstudio import daily, extract, gateways, release, review
from dcstudio.cache import Cache
from dcstudio.central import CentralError, MockCentralAdapter, pull
from dcstudio.equipment import EquipmentDefinition, load_library
from dcstudio.faceplate import check_faceplate, load_faceplates, preview
from dcstudio.gateway import GatewayError, SandboxGateway, verify_in_sandbox
from dcstudio.ignition import effective_node, export_node, index_types, inheritance_cycles, load_document, members_of, missing_type_refs
from dcstudio.instances import instance_document
from dcstudio.match import match_type
from dcstudio.package import PackageRefused, build_package, verify_package
from dcstudio.plan import check_plan, create_plan
from dcstudio.simulate import load_scenario, run_scenario
from dcstudio.sites import SitePlan, compare_sites, load_site, resolve_site
from dcstudio.validation import Issue, blocks_production, summary, validate_types

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "equipment"
FACEPLATES = ROOT / "library" / "faceplates"
SANDBOX_TOKEN = ROOT / "sandbox" / "secrets" / "gateway-api-token"


def _print(payload: Any) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def _issues(issues: list[Issue]) -> dict[str, Any]:
    return {"summary": summary(issues), "issues": [issue.as_dict() for issue in issues]}


def _definition(definitions: list[EquipmentDefinition], definition_id: str) -> EquipmentDefinition:
    for item in definitions:
        if item.id == definition_id:
            return item
    raise ValueError(f"Equipment definition {definition_id!r} is not in the library.")


def _faceplate_issues(plan: SitePlan, types: dict, definitions: list[EquipmentDefinition], faceplates: dict) -> list[Issue]:
    issues: list[Issue] = []
    checked: set[tuple[str, str]] = set()
    by_id = {item.id: item for item in definitions}
    for item in plan.equipment:
        definition = by_id[item.definition_id]
        if not definition.faceplate_ref or (definition.id, item.type_id) in checked:
            continue
        checked.add((definition.id, item.type_id))
        contract = faceplates.get(definition.faceplate_ref)
        if contract is None:
            issues.append(Issue("error", "faceplate-missing", f"{definition.id} names faceplate {definition.faceplate_ref}, which is not in the library.", item.id))
            continue
        issues.extend(check_faceplate(contract, definition, effective_node(types, item.type_id)))
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dcstudio", description="Engineering studio for Ignition UDTs. Only `sandbox verify` contacts a gateway.")
    parser.add_argument("--library", type=Path, default=LIBRARY)
    parser.add_argument("--faceplates", type=Path, default=FACEPLATES)
    sub = parser.add_subparsers(dest="command", required=True)

    for name, text in (("types", "List UDT type ids, parents, and member counts."), ("match", "Classify each UDT against the library.")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("path", type=Path)

    export_cmd = sub.add_parser("export", help="Write the document back out.")
    export_cmd.add_argument("path", type=Path)
    export_cmd.add_argument("--out", type=Path, required=True)

    validate_cmd = sub.add_parser("validate", help="Validate a UDT type document.")
    validate_cmd.add_argument("path", type=Path)
    validate_cmd.add_argument("--target", choices=["standard", "edge"], default="standard")

    site_cmd = sub.add_parser("site", help="Check or compare site files.")
    site_sub = site_cmd.add_subparsers(dest="site_command", required=True)
    check_cmd = site_sub.add_parser("check")
    check_cmd.add_argument("site", type=Path)
    check_cmd.add_argument("--udts", type=Path, required=True)
    compare_cmd = site_sub.add_parser("compare")
    compare_cmd.add_argument("left", type=Path)
    compare_cmd.add_argument("right", type=Path)
    compare_cmd.add_argument("--udts", type=Path, required=True)

    instances_cmd = sub.add_parser("instances", help="Write UDT instance tag JSON for a site.")
    instances_cmd.add_argument("site", type=Path)
    instances_cmd.add_argument("--udts", type=Path, required=True)
    instances_cmd.add_argument("--out", type=Path, required=True)

    simulate_cmd = sub.add_parser("simulate", help="Run a deterministic scenario.")
    simulate_cmd.add_argument("scenario", type=Path)
    simulate_cmd.add_argument("--faceplate", action="store_true", help="Add a faceplate data preview for each step.")

    faceplate_cmd = sub.add_parser("faceplate", help="Check a faceplate contract against a definition and UDT.")
    faceplate_cmd.add_argument("faceplate_id")
    faceplate_cmd.add_argument("--udts", type=Path, required=True)
    faceplate_cmd.add_argument("--type", dest="type_id", required=True)
    faceplate_cmd.add_argument("--definition")

    package_cmd = sub.add_parser("package", help="Build or verify a deployment package.")
    package_sub = package_cmd.add_subparsers(dest="package_command", required=True)
    build_cmd = package_sub.add_parser("build")
    build_cmd.add_argument("site", type=Path)
    build_cmd.add_argument("--udts", type=Path, required=True)
    build_cmd.add_argument("--out", type=Path, required=True)
    build_cmd.add_argument("--created-at", default="")
    build_cmd.add_argument("--source-revision", default="")
    verify_cmd = package_sub.add_parser("verify")
    verify_cmd.add_argument("folder", type=Path)

    central_cmd = sub.add_parser("central", help="Read from Central. Only the mock adapter exists.")
    central_sub = central_cmd.add_subparsers(dest="central_command", required=True)
    pull_cmd = central_sub.add_parser("pull")
    pull_cmd.add_argument("resource_type")
    pull_cmd.add_argument("--mock", type=Path, required=True, help="Folder of synthetic fixture files.")
    pull_cmd.add_argument("--cache", type=Path, required=True)
    pull_cmd.add_argument("--full", action="store_true")
    pull_cmd.add_argument("--policy", choices=["keep-local", "take-remote"], default="keep-local")

    cache_cmd = sub.add_parser("cache", help="Inspect or restore the local cache.")
    cache_sub = cache_cmd.add_subparsers(dest="cache_command", required=True)
    for name in ("status", "restore"):
        cmd = cache_sub.add_parser(name)
        cmd.add_argument("folder", type=Path)

    plan_cmd = sub.add_parser("plan", help="Read-only deployment plan against a gateway export.")
    plan_sub = plan_cmd.add_subparsers(dest="plan_command", required=True)
    create_cmd = plan_sub.add_parser("create")
    create_cmd.add_argument("package", type=Path)
    create_cmd.add_argument("--out", type=Path, required=True)
    create_cmd.add_argument("--created-at", default="")
    plan_check_cmd = plan_sub.add_parser("check")
    plan_check_cmd.add_argument("plan", type=Path)
    plan_check_cmd.add_argument("--approval", type=Path)
    for cmd in (create_cmd, plan_check_cmd):
        cmd.add_argument("--current-udts", type=Path, required=True)
        cmd.add_argument("--current-tags", type=Path, required=True)

    sandbox_cmd = sub.add_parser("sandbox", help="Import a package into the local sandbox gateway and compare.")
    sandbox_sub = sandbox_cmd.add_subparsers(dest="sandbox_command", required=True)
    sandbox_verify = sandbox_sub.add_parser("verify")
    sandbox_verify.add_argument("package", type=Path)
    sandbox_verify.add_argument("--url", default="http://127.0.0.1:18088")
    sandbox_verify.add_argument("--token-file", type=Path, default=SANDBOX_TOKEN)
    sandbox_verify.add_argument("--provider", default="default")
    sandbox_verify.add_argument("--checked-at", default="")
    sandbox_verify.add_argument("--out", type=Path)

    extract_cmd = sub.add_parser("extract", help="Read a PDF, scan, or screenshot in the local OCR container and list candidate points.")
    extract_cmd.add_argument("document", type=Path)
    extract_cmd.add_argument("--out", type=Path)
    extract_cmd.add_argument("--image", default=extract.IMAGE)

    release_cmd = sub.add_parser("release", help="Release checks on an export or gateway backup. Reads files only.")
    release_sub = release_cmd.add_subparsers(dest="release_command", required=True)
    rel = {name: release_sub.add_parser(name) for name in ("check", "compare", "alarms", "points", "parents")}
    rel["check"].add_argument("path", type=Path)
    rel["compare"].add_argument("a", type=Path)
    rel["compare"].add_argument("b", type=Path)
    rel["compare"].add_argument("--rename", action="append", default=[], help="old=new, applied to names in B before matching")
    rel["alarms"].add_argument("a", type=Path)
    rel["alarms"].add_argument("b", type=Path, nargs="?")
    rel["alarms"].add_argument("--rename", action="append", default=[])
    rel["points"].add_argument("path", type=Path)
    rel["points"].add_argument("--type", required=True)
    rel["points"].add_argument("--list", type=Path, required=True)
    rel["points"].add_argument("--offset", type=int, default=0)
    rel["parents"].add_argument("path", type=Path)
    rel["parents"].add_argument("--table", type=Path, required=True)
    for name in ("points", "parents"):
        rel[name].add_argument("--sheet", default="")
        for column in ("point", "register", "data-type", "available") if name == "points" else ("udt", "parent"):
            rel[name].add_argument("--" + column + "-column", default=None)
    for cmd in rel.values():
        cmd.add_argument("--provider", default="")
        cmd.add_argument("--json", action="store_true", help="print the whole result as JSON")
        cmd.add_argument("--csv", type=Path, help="also write the rows as CSV")

    review_cmd = sub.add_parser("review", help="Check the tag exports this branch changed. Reads git and files only.")
    review_cmd.add_argument("--base", default="origin/main", help="the branch the pull request goes into")
    review_cmd.add_argument("--out", type=Path, default=Path("udt-review"), help="folder for summary.md, results.json and CSVs")
    review_cmd.add_argument("--strict", action="store_true", help="also fail when there is something to look at")
    review_cmd.add_argument("--exclude", action="append", default=list(review.DEFAULT_EXCLUDE), help="path pattern to leave out")

    status_cmd = sub.add_parser("status", help="Write the daily status summary (work/status/latest.md). Reads gateways read only; summaries only.")
    status_cmd.add_argument("--out", type=Path, default=ROOT / "work" / "status", help="folder for latest.md and the daily files")
    status_cmd.add_argument("--library-file", type=Path, default=ROOT / "library" / "udts" / "datacenter-all.json", help="the UDTs to compare each gateway with")
    status_cmd.add_argument("--no-gateways", action="store_true", help="repository and work/ only")

    args = parser.parse_args(argv)
    try:
        return _run(args)
    except CentralError as exc:
        print(f"error: Central: {exc}", file=sys.stderr)
        return 2
    except GatewayError as exc:
        print(f"error: sandbox: {exc}", file=sys.stderr)
        return 2
    except extract.ExtractError as exc:
        print(f"error: extract: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _release(args: argparse.Namespace) -> int:
    """Exit 0 when nothing was found, 1 when there is something for a person to look at."""

    def load(path: Path) -> release.Export:
        return release.load_export(path.read_bytes(), path.name, args.provider)

    action = args.release_command
    renames = release.parse_renames("\n".join(getattr(args, "rename", []) or []))
    if action == "check":
        result = release.clean_check(load(args.path))
        rows, found = result["findings"], len(result["findings"])
    elif action == "compare":
        result = release.compare(load(args.a), load(args.b), renames)
        rows = result["rows"]
        found = len(rows)
    elif action == "alarms":
        result = release.alarm_report(load(args.a), load(args.b) if args.b else None, renames)
        rows = result["rows"]
        found = len(rows) if args.b else 0
    elif action == "points":
        columns = {key: value for key, value in (("point", args.point_column), ("register", args.register_column),
                                                 ("dataType", args.data_type_column), ("available", args.available_column)) if value}
        result = release.points_check(load(args.path), args.type, args.list.read_bytes(), args.list.name, args.sheet, columns, args.offset)
        rows = result["rows"]
        found = sum(1 for row in rows if row["status"] not in {"match", "not available"})
    else:
        columns = {key: value for key, value in (("udt", args.udt_column), ("parent", args.parent_column)) if value}
        result = release.parent_check(load(args.path), args.table.read_bytes(), args.table.name, args.sheet, columns)
        rows = result["rows"]
        found = sum(1 for row in rows if row["status"] != "match")
    if args.csv:
        args.csv.write_text(result["csv"], encoding="utf-8")
    if args.json:
        _print({key: value for key, value in result.items() if key != "csv"})
    else:
        print(json.dumps(result.get("counts", {}), ensure_ascii=False))
        for row in rows[:200]:
            print("  " + " | ".join("" if row.get(key) is None else str(row.get(key)) for key in row if key not in {"raw", "other", "line", "available", "severity"}))
        if len(rows) > 200:
            print(f"  ... {len(rows) - 200} more; use --csv for all of them.")
    return 1 if found else 0


def _run(args: argparse.Namespace) -> int:
    if args.command == "status":
        print(_status(args))
        return 0
    if args.command == "review":
        try:
            base, changes = review.changes_from_git(Path.cwd(), args.base, tuple(args.exclude))
        except (OSError, subprocess.CalledProcessError) as exc:
            detail = getattr(exc, "stderr", b"") or b""
            print(f"error: git: {detail.decode('utf-8', 'replace').strip() or exc}", file=sys.stderr)
            return 2
        report = review.review(changes, args.strict)
        print(review.write(report, args.out, base))
        return 1 if report["failed"] else 0

    if args.command == "release":
        try:
            return _release(args)
        except release.ReleaseError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    if args.command == "extract":
        report = extract.extract(args.document.read_bytes(), args.document.name, args.image)
        if args.out:
            args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            _print({key: value for key, value in report.items() if key != "pages"})
        else:
            _print(report)
        return 0

    if args.command == "sandbox":
        token = args.token_file.read_text(encoding="utf-8").strip()
        report = verify_in_sandbox(args.package, SandboxGateway(args.url, token), args.provider, args.checked_at)
        if args.out:
            args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        _print(report)
        return 0 if report["passed"] else 1

    if args.command == "central":
        adapter = MockCentralAdapter(args.mock)
        result = pull(adapter, args.resource_type)
        report = Cache(args.cache).sync(result.records, adapter.source_system, full=args.full, policy=args.policy)
        _print({"capabilities": adapter.capabilities(), "sync": report, "rejected": result.rejected, "audit": result.audit})
        return 1 if result.rejected or report["conflicts"] else 0

    if args.command == "cache":
        cache = Cache(args.folder)
        if args.cache_command == "restore":
            print(f"Restored {cache.restore_last_good()}.")
            return 0
        status = cache.status()
        _print(status)
        return 0 if status["integrityOk"] else 1

    if args.command == "plan":
        if args.plan_command == "create":
            plan = create_plan(args.package, args.current_udts, args.current_tags, args.created_at)
            args.out.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            _print(plan)
            return 1 if plan["blockedReasons"] else 0
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        approval = json.loads(args.approval.read_text(encoding="utf-8")) if args.approval else None
        result = check_plan(plan, args.current_udts, args.current_tags, approval)
        _print(result)
        return 0 if result["approvable"] else 1

    if args.command == "package" and args.package_command == "verify":
        result = verify_package(args.folder)
        _print(result)
        return 0 if result["ok"] else 1

    if args.command == "simulate":
        definitions = load_library(args.library)
        scenario = load_scenario(args.scenario)
        definition = _definition(definitions, str(scenario.get("definitionId")))
        result = run_scenario(scenario, definition)
        if args.faceplate and definition.faceplate_ref:
            contract = load_faceplates(args.faceplates).get(definition.faceplate_ref)
            if contract is not None:
                result["faceplatePreview"] = [preview(contract, definition, snapshot) for snapshot in result["trace"]]
        _print(result)
        return 0 if result["passed"] else 1

    if args.command == "site" and args.site_command == "compare":
        document = load_document(args.udts)
        types = index_types(document)
        definitions = load_library(args.library)
        left = resolve_site(load_site(args.left), document, types, definitions)
        right = resolve_site(load_site(args.right), document, types, definitions)
        _print(compare_sites(left, right))
        return 0

    source = args.udts if hasattr(args, "udts") else args.path
    document = load_document(source)
    types = index_types(document)

    if args.command == "types":
        cycles = inheritance_cycles(types)
        for type_id, node in types.items():
            print(f"{type_id}\tparent={node.type_id or '(root)'}\tmembers={len(members_of(node))}")
        for cycle in cycles:
            print(f"blocking: inheritance cycle {cycle}", file=sys.stderr)
        for ref in missing_type_refs(document, types):
            print(f"warning: missing type reference {ref}", file=sys.stderr)
        return 1 if cycles else 0

    if args.command == "export":
        cycles = inheritance_cycles(types)
        if cycles:
            print("error: inheritance cycle blocks export: " + "; ".join(cycles), file=sys.stderr)
            return 1
        args.out.write_text(json.dumps(export_node(document), indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}. Gateway import has not been run.")
        return 0

    if args.command == "validate":
        issues = validate_types(document, types, args.target)
        _print({"source": str(args.path), "target": args.target, **_issues(issues), "productionReady": not blocks_production(issues)})
        return 1 if blocks_production(issues) else 0

    definitions = load_library(args.library)

    if args.command == "match":
        cycles = inheritance_cycles(types)
        report = [match_type(type_id, effective_node(types, type_id), definitions).as_dict() for type_id in types]
        blocked = any(not item["productionExportAllowed"] for item in report)
        _print(
            {
                "source": str(args.path),
                "inheritanceCycles": cycles,
                "missingTypeReferences": missing_type_refs(document, types),
                "results": report,
                "productionExportAllowed": not blocked and not cycles,
                "gatewayVerified": False,
            }
        )
        return 1 if cycles or blocked else 0

    if args.command == "faceplate":
        contract = load_faceplates(args.faceplates).get(args.faceplate_id)
        if contract is None:
            raise ValueError(f"Faceplate {args.faceplate_id!r} is not in {args.faceplates}.")
        if args.type_id not in types:
            raise ValueError(f"UDT type {args.type_id!r} is not in {args.udts}.")
        definition_id = args.definition or next((d.id for d in definitions if d.faceplate_ref == contract.id), None)
        if definition_id is None:
            raise ValueError("No definition names this faceplate. Pass --definition.")
        issues = check_faceplate(contract, _definition(definitions, definition_id), effective_node(types, args.type_id))
        _print({"faceplateId": contract.id, "definitionId": definition_id, "udtType": args.type_id, **_issues(issues)})
        return 1 if blocks_production(issues) else 0

    site = load_site(args.site)
    plan = resolve_site(site, document, types, definitions)
    faceplate_issues = _faceplate_issues(plan, types, definitions, load_faceplates(args.faceplates))
    issues = [*plan.issues, *faceplate_issues]

    if args.command == "site":
        _print(
            {
                "siteId": plan.site_id,
                "synthetic": plan.synthetic,
                "target": plan.target,
                "equipment": [item.as_dict() for item in plan.equipment],
                **_issues(issues),
                "productionReady": not blocks_production(issues) and not plan.synthetic,
            }
        )
        return 1 if blocks_production(issues) else 0

    if args.command == "instances":
        args.out.write_text(json.dumps(instance_document(plan), indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}. Gateway import has not been run. Issues: {summary(issues)}.")
        return 1 if blocks_production(issues) else 0

    try:
        manifest = build_package(args.out, plan, site, document, types, faceplate_issues, args.created_at, args.source_revision)
    except PackageRefused as refused:
        _print({"refused": True, **_issues(refused.issues)})
        return 1
    _print(manifest)
    return 0 if manifest["productionReady"] else 1


def _with_dotenv() -> dict[str, str]:
    """The environment, plus the Dev and QA addresses from .env when they are not set.

    compose passes DEV_GATEWAY_URL and QA_GATEWAY_URL into the Forge container only. Read here, the
    status sees the same gateways on the PC as in the container. Only these two names are read.
    """

    import os

    env = dict(os.environ)
    try:
        lines = (ROOT / ".env").read_text(encoding="utf-8").splitlines()
    except OSError:
        return env
    for line in lines:
        key, _, value = line.strip().partition("=")
        name = {"DEV_GATEWAY_URL": "FORGE_DEV_URL", "QA_GATEWAY_URL": "FORGE_QA_URL"}.get(key.strip())
        if name and value.strip() and not (env.get(name) or env.get(name.replace("FORGE_", "DCSTUDIO_"))):
            env[name] = value.strip().strip('"').strip("'")
    return env


def _status(args: argparse.Namespace) -> str:
    """The daily status. The sandbox, and Dev and QA only when each is set up; every gateway call is a read."""

    from dcstudio.evidence import EngineeringStore
    from dcstudio.settings import setting
    from dcstudio.testbench import ResultStore

    work = ROOT / "work"
    connect: list[tuple[str, str, Any]] = []
    not_set_up: list[dict[str, str]] = []
    if not args.no_gateways:
        sandbox_url = setting("SANDBOX_URL", "http://127.0.0.1:18088")
        if SANDBOX_TOKEN.exists():
            connect.append(("sandbox", "Sandbox (this PC)", lambda: SandboxGateway(sandbox_url, SANDBOX_TOKEN.read_text(encoding="utf-8").strip(), timeout=120)))
        else:
            not_set_up.append({"name": "sandbox", "label": "Sandbox (this PC)", "reason": "no API key yet (README, section 3)"})
        configured = {g.name: g for g in gateways.configured(_with_dotenv())}
        for name, label in gateways.NAMED:
            found = configured.get(name)
            if found and found.ready:
                connect.append((name, label, lambda g=found: SandboxGateway(g.url, g.token_file.read_text(encoding="utf-8").strip(), timeout=120)))
            else:
                reason = "no address in .env" if not found else (found.problem or "no API key from the gateway's owner yet")
                not_set_up.append({"name": name, "label": label, "reason": reason})
    previous = daily.load_previous(args.out)
    status = daily.build(root=ROOT, library=load_document(args.library_file), latest_bench=ResultStore(work / "testbench").latest(),
                         runs=EngineeringStore(work / "engineering").list_runs(), gateways=connect, not_set_up=not_set_up, previous=previous)
    return str(daily.write(args.out, status, previous))


if __name__ == "__main__":
    raise SystemExit(main())
