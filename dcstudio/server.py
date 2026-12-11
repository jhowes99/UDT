"""Local UDT editor.

    python -m dcstudio.server [path\\to\\udts.json]

Binds to 127.0.0.1. With no path it opens the data center UDT library. The
source export is never overwritten. Edits are saved to
work\\<source name>.edited.json unless --save names another file, and unsaved
edits are saved every two minutes unless --autosave 0.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import copy
import hashlib
import json
import os
import re
import socket
import threading
from dataclasses import dataclass
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from dcstudio import extract, gateways
from dcstudio.addresses import AddressError
from dcstudio.approvals import ApprovalError, decide, history
from dcstudio.diff import diff_documents, summarize
from dcstudio.drift import drift
from dcstudio.mib import MibError, parse as parse_mib, suggest as suggest_oids
from dcstudio.perspective import build as build_faceplates
from dcstudio.sim import SimError, prove as prove_with_simulator, prove_faults, read_faults, write_faults
from dcstudio.learn import standard_preview
from dcstudio import release
from dcstudio.standards import StandardsError, load_standards
from dcstudio.ignition import effective_node, index_types, load_document, parse_document
from dcstudio.repo import RepoError, commit, head_text, library_target
from dcstudio.match import match_type
from dcstudio.sparkplug import SparkplugError, as_document, plan_udt, read_metrics
from dcstudio.backup import BackupError, read_backup_types
from dcstudio.bulk import BulkError, plan_instances, read_table, sandbox_check, template_for
from dcstudio.build import verify_and_build
from dcstudio.evidence import EngineeringStore, export_zip, git_metadata, impact, reuse_suggestions, write_evidence
from dcstudio.graph import TEMPLATES, GraphError, GraphStore, compare_graphs, generate_instances, to_csv, validate as validate_graph
from dcstudio.graph_ocr import DEMO_SOURCE as OCR_DEMO_SOURCE, DEMO_TEXT as OCR_DEMO_TEXT, build_graph as build_ocr_graph, propose as propose_graph
from dcstudio.graph_table import FIELDS as EXPORT_FIELDS, LABELS as EXPORT_LABELS, columns as export_columns, guess_mapping as guess_export_mapping, propose as propose_from_export, read_rows as read_export_rows
from dcstudio.equipment import load_library
from dcstudio.gateway import IN_CONTAINER, LOOPBACK, GatewayError, SandboxGateway
from dcstudio.testbench import CHECKS as BENCH_CHECKS, LIBRARY as BENCH_LIBRARY, LIBRARY_CHECKS as BENCH_LIBRARY_CHECKS, NOTE as BENCH_NOTE, ResultStore, Runner, applicable as bench_applicable, rows as bench_rows, services as bench_services
from dcstudio.workspace import EditError, Workspace


ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
LIBRARY = ROOT / "library" / "equipment"
STANDARDS = ROOT / "library" / "standards"
SIM_DIR = ROOT / "work" / "sim"
OEM_SOURCES = ROOT / "library" / "oem" / "ups.sources.json"
MAX_BODY = 1_000_000
MAX_UPLOAD = 40_000_000
MAX_BACKUP_UPLOAD = 700_000_000
SANDBOX_URL = os.environ.get("DCSTUDIO_SANDBOX_URL", "http://127.0.0.1:18088")
SANDBOX_PUBLIC_URL = os.environ.get("DCSTUDIO_SANDBOX_PUBLIC_URL", SANDBOX_URL)
SANDBOX_TOKEN = ROOT / "sandbox" / "secrets" / "gateway-api-token"
BUILDS = ROOT / "work" / "builds"
UDT_SOURCES = [
    ("Library", ROOT / "library" / "udts", "*.json"),
    ("Example", ROOT / "examples", "*/udts.json"),
    ("Imported", ROOT / "work" / "imports", "*.json"),
]


# The pages' style sheets and scripts: /css/<name>.css and /js/<name>.js, plain names only.
ASSET = re.compile(r"/(css|js)/([a-z0-9-]+)\.(css|js)")
ASSET_TYPES = {"css": "text/css; charset=utf-8", "js": "text/javascript; charset=utf-8"}
PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/graph.html": ("graph.html", "text/html; charset=utf-8"),
    "/test.html": ("test.html", "text/html; charset=utf-8"),
    "/learn.html": ("learn.html", "text/html; charset=utf-8"),
    "/release.html": ("release.html", "text/html; charset=utf-8"),
    "/logo.png": ("logo.png", "image/png"),
}


def static_asset(path: str) -> tuple[Path, str] | None:
    """The file behind a page or asset URL, or None. Only the pages above, static/css/*.css and static/js/*.js are served."""
    if path in PAGES:
        name, content_type = PAGES[path]
        return STATIC / name, content_type
    found = ASSET.fullmatch(path)
    if not found or found.group(1) != found.group(3):
        return None
    file = STATIC / found.group(1) / (found.group(2) + "." + found.group(3))
    return (file, ASSET_TYPES[found.group(3)]) if file.is_file() else None


class HttpError(Exception):
    """Answer with this status and message instead of the handler's result."""

    def __init__(self, status: HTTPStatus, message: str) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Route:
    """How one API URL is answered.

    handler: the Handler method. GET handlers get the parsed query string, POST handlers the JSON body.
    locked:  run the handler and send the answer while holding the workspace lock.
    summary: answer with the workspace summary, with the handler's result (if any) as "import".
    limit:   the largest request body accepted, in bytes.
    errors:  exceptions answered as 400 Bad Request with their message.
    """

    handler: str
    locked: bool = False
    summary: bool = False
    limit: int = MAX_BODY
    errors: tuple[type[Exception], ...] = ()


def _read(handler: str) -> Route:
    return Route(handler, locked=True, errors=(EditError, BulkError, RepoError))


def _edit(handler: str, limit: int = MAX_BODY) -> Route:
    return Route(handler, locked=True, summary=True, limit=limit, errors=(EditError, AddressError, ApprovalError, RepoError))


def _graph(handler: str, limit: int = MAX_BODY, errors: tuple[type[Exception], ...] = (GraphError,)) -> Route:
    return Route(handler, limit=limit, errors=errors)


GET_ROUTES: dict[str, Route] = {
    "/api/v1/workspace": _read("get_workspace"),
    "/api/v1/udts/detail": _read("get_udt_detail"),
    "/api/v1/udts/export": _read("get_udt_export"),
    "/api/v1/oem/sources": _read("get_oem_sources"),
    "/api/v1/library": _read("get_library"),
    "/api/v1/gateway/providers": _read("get_gateway_providers"),
    "/api/v1/gateways": _read("get_gateways"),
    "/api/v1/evidence": _read("get_evidence"),
    "/api/v1/evidence/export": _read("get_evidence_export"),
    "/api/v1/graphs": _read("get_graphs"),
    "/api/v1/graphs/one": _read("get_graph"),
    "/api/v1/graphs/compare": _read("get_graph_compare"),
    "/api/v1/graphs/csv": _read("get_graph_csv"),
    "/api/v1/engineering/search": _read("get_reuse_search"),
    "/api/v1/engineering/impact": _read("get_impact"),
    "/api/v1/build/file": _read("get_build_file"),
    "/api/v1/equipment": _read("get_equipment"),
    "/api/v1/drift": _read("get_drift"),
    "/api/v1/diff": _read("get_diff"),
    "/api/v1/instances/template": _read("get_instance_template"),
    "/api/v1/sim/faults": Route("get_sim_faults", locked=True, errors=(SimError, ValueError)),
    "/api/v1/learn/standard": Route("get_learn_standard", locked=True, errors=(StandardsError,)),
    "/api/v1/testbench": _read("get_testbench"),
    "/api/v1/testbench/history": _read("get_testbench_history"),
    "/api/v1/testbench/run": _read("get_testbench_run"),
    # Not under the workspace lock: it waits on the gateway, and reads nothing of the workspace.
    "/api/v1/testbench/status": Route("get_testbench_status"),
    "/api/v1/release/slots": Route("get_release_slots", locked=True),
}

POST_ROUTES: dict[str, Route] = {
    # Edits to the workspace: each answers with the new workspace summary.
    "/api/v1/udts/edit": _edit("post_edit"),
    "/api/v1/undo": _edit("post_undo"),
    "/api/v1/redo": _edit("post_redo"),
    "/api/v1/save": _edit("post_save"),
    "/api/v1/import": _edit("_import", MAX_UPLOAD),
    "/api/v1/library/load": _edit("_load"),
    "/api/v1/import-backup": _edit("_import_backup", MAX_BACKUP_UPLOAD),
    "/api/v1/gateway/pull": _edit("_pull"),
    "/api/v1/addresses/record": _edit("post_addresses_record"),
    "/api/v1/addresses/verify": _edit("post_addresses_verify"),
    "/api/v1/git/commit": _edit("post_git_commit"),
    "/api/v1/equipment/decide": _edit("post_equipment_decide"),
    # A preview answers with the plan; creating answers with the workspace summary.
    "/api/v1/sparkplug": Route("post_sparkplug", locked=True, limit=MAX_UPLOAD, errors=(EditError, AddressError, ApprovalError, RepoError)),
    # Work that reads a copy of the workspace, or none of it.
    "/api/v1/extract": Route("post_extract", limit=MAX_UPLOAD),
    "/api/v1/engineering/snapshot": Route("post_snapshot", errors=(ValueError, FileExistsError)),
    "/api/v1/build": Route("_build", errors=(EditError,)),
    "/api/v1/instances": Route("_instances", limit=MAX_UPLOAD, errors=(EditError, BulkError)),
    "/api/v1/mib": Route("_mib", limit=MAX_UPLOAD, errors=(MibError,)),
    "/api/v1/faceplates": Route("post_faceplates", errors=(ValueError,)),
    "/api/v1/sim/prove": Route("post_sim_prove", errors=(EditError, SimError)),
    "/api/v1/sim/faults": Route("post_sim_faults", errors=(SimError, ValueError, TypeError)),
    "/api/v1/sim/faults/check": Route("post_sim_faults_check", errors=(EditError, SimError)),
    "/api/v1/testbench/run": Route("post_testbench_run", errors=(ValueError,)),
    "/api/v1/testbench/stop": Route("post_testbench_stop"),
    # Release checks: files held in memory in slot A or B, never written to disk.
    "/api/v1/release/load": Route("post_release_load", limit=MAX_BACKUP_UPLOAD, errors=(release.ReleaseError,)),
    "/api/v1/release/workspace": Route("post_release_workspace", errors=(release.ReleaseError,)),
    "/api/v1/release/clear": Route("post_release_clear", errors=(release.ReleaseError,)),
    "/api/v1/release/check": Route("post_release_check", errors=(release.ReleaseError,)),
    "/api/v1/release/compare": Route("post_release_compare", errors=(release.ReleaseError,)),
    "/api/v1/release/alarms": Route("post_release_alarms", errors=(release.ReleaseError,)),
    "/api/v1/release/points": Route("post_release_points", limit=MAX_UPLOAD, errors=(release.ReleaseError,)),
    "/api/v1/release/parents": Route("post_release_parents", limit=MAX_UPLOAD, errors=(release.ReleaseError,)),
    # Local graphs, stored under work/engineering/graphs.
    "/api/v1/graphs/create": _graph("post_graph_create"),
    "/api/v1/graphs/op": _graph("post_graph_op"),
    "/api/v1/graphs/undo": _graph("post_graph_undo"),
    "/api/v1/graphs/redo": _graph("post_graph_redo"),
    "/api/v1/graphs/clone": _graph("post_graph_clone"),
    "/api/v1/graphs/import": _graph("post_graph_import"),
    "/api/v1/graphs/template": _graph("post_graph_template"),
    "/api/v1/graphs/validate": _graph("post_graph_validate"),
    "/api/v1/graphs/generate": _graph("post_graph_generate"),
    "/api/v1/graphs/ocr": _graph("post_graph_ocr", MAX_UPLOAD),
    "/api/v1/graphs/ocr-demo": _graph("post_graph_ocr_demo"),
    "/api/v1/graphs/from-ocr": _graph("post_graph_from_ocr"),
    "/api/v1/graphs/table-columns": _graph("post_graph_table_columns", MAX_UPLOAD, (GraphError, BulkError)),
    "/api/v1/graphs/table": _graph("post_graph_table", MAX_UPLOAD, (GraphError, BulkError)),
}


def arg(query: dict[str, list[str]], key: str, default: str = "") -> str:
    """The first value of a query-string parameter."""
    return query.get(key, [default])[0]


def as_dict(body: Any) -> dict[str, Any]:
    return body if isinstance(body, dict) else {}


def text(body: dict[str, Any], key: str, default: str = "") -> str:
    return str(body.get(key) or default)


def udt_files(sources: list[tuple[str, Path, str]] = UDT_SOURCES) -> list[dict[str, str]]:
    found = []
    for group, folder, pattern in sources:
        if folder.is_dir():
            for path in sorted(folder.glob(pattern)):
                found.append({"group": group, "name": str(path.relative_to(folder)), "id": f"{group}:{path.relative_to(folder).as_posix()}", "path": str(path)})
    return found


def sandbox_gateway(url: str = SANDBOX_URL, token_file: Path = SANDBOX_TOKEN, timeout: float = 120) -> SandboxGateway:
    """A client for the sandbox, or for a Dev or QA gateway that is set up. SandboxGateway refuses any other host."""
    named = gateways.lookup(url)
    if named:
        if named.problem:
            raise GatewayError(f"{named.label} at {url} is refused: {named.problem}")
        token_file = named.token_file
    if not token_file.exists():
        raise GatewayError(f"No API token at {token_file}. See sandbox/README.md.")
    return SandboxGateway(url, token_file.read_text(encoding="utf-8").strip(), timeout)


def loopback_host_header(value: str | None) -> bool:
    """True when a Host header names this PC: 127.0.0.1, localhost or [::1], any port.

    The browser sends the name from the address bar. A page that rebinds its
    own domain to 127.0.0.1 still sends that domain, so it is refused here.
    """
    if not value:
        return False
    host = value.strip().lower()
    if host.startswith("["):
        host = host[1:host.find("]")] if "]" in host else ""
    else:
        host = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
    return host in LOOPBACK


class EditorServer(ThreadingHTTPServer):
    # Windows lets a second SO_REUSEADDR socket share a listening port, so two
    # editors could answer on the same address. Claim the port exclusively.
    allow_reuse_address = False

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def start_autosave(workspace: Workspace, lock: threading.Lock, seconds: float) -> threading.Event:
    """Save the working copy every `seconds` while there are unsaved edits. Set the event to stop."""

    stop = threading.Event()
    workspace.autosave_seconds = int(seconds)

    def run() -> None:
        while not stop.wait(seconds):
            with lock:
                if not workspace.dirty:
                    continue
                try:
                    workspace.save()
                except (EditError, OSError) as exc:
                    workspace.autosave_error = str(exc)

    threading.Thread(target=run, name="autosave", daemon=True).start()
    return stop


def make_handler(
    workspace: Workspace,
    sources: list[tuple[str, Path, str]] = UDT_SOURCES,
    imports_dir: Path = ROOT / "work" / "imports",
    extractor: Callable[[bytes, str], dict[str, Any]] = extract.extract,
    lock: threading.Lock | None = None,
    gateway_for: Callable[[str], SandboxGateway] = sandbox_gateway,
    builds_dir: Path = BUILDS,
    equipment_dir: Path | None = None,
    sim_dir: Path = SIM_DIR,
    testbench_dir: Path | None = None,
) -> type[BaseHTTPRequestHandler]:
    lock = lock or threading.Lock()
    equipment_dir = equipment_dir or LIBRARY

    def snapshot() -> tuple[Any, dict[str, Any]]:
        """A copy of the workspace, so a long sandbox check never holds the lock."""
        with lock:
            root = copy.deepcopy(workspace.root)
        return root, index_types(root)

    def sandbox() -> SandboxGateway:
        try:
            return gateway_for(SANDBOX_URL)
        except GatewayError as exc:
            raise EditError(f"Sandbox not reachable: {exc}") from exc

    def build(type_id: str, use_sandbox: bool = True) -> dict[str, Any]:
        """Verify & build one UDT, or every UDT when type_id is empty, and write its evidence."""
        with lock:
            document = workspace.export_type(type_id) if type_id else workspace.export()
            label = type_id.split("/")[-1] if type_id else Path(str(workspace.source)).stem
        stamp = datetime.now().astimezone()
        folder = builds_dir / f"{stamp:%Y%m%d-%H%M%S}-{label}"
        gateway = None
        sandbox_note = None
        if use_sandbox:
            try:
                gateway = gateway_for(SANDBOX_URL)
            except GatewayError as exc:
                sandbox_note = str(exc)
        report = verify_and_build(document, workspace.definitions, folder, stamp.isoformat(timespec="seconds"), gateway, label=label, addresses=workspace.addresses, standards=workspace.standards)
        if sandbox_note:
            report["checks"][-1]["summary"] = "Sandbox not checked: " + sandbox_note
            report["checks"][-1]["status"] = "skipped"
            report["readyForTest"] = False
            report["productionReady"] = False
            report["sandboxPassed"] = None
        report["build"] = folder.name
        evidence = write_evidence(report, document, folder, EngineeringStore(builds_dir.parent / "engineering"), source=str(workspace.source), git=git_metadata(ROOT))
        report["localVerification"] = evidence["state"]
        report["localVerificationLabel"] = evidence["stateLabel"]
        report["evidence"] = {"id": evidence["id"], "state": evidence["state"], "stateLabel": evidence["stateLabel"], "publishing": evidence["publishing"]}
        return report

    def prove(type_id: str, via: str = "") -> dict[str, Any]:
        root, types = snapshot()
        return prove_with_simulator(root, types, type_id, sandbox(), sim_dir, via=via)

    def faults(type_id: str) -> dict[str, Any]:
        root, types = snapshot()
        return prove_faults(root, types, type_id, sandbox(), sim_dir)

    def faceplates(type_id: str = "", use_sandbox: bool = True) -> dict[str, Any]:
        types = snapshot()[1]
        gateway = None
        if use_sandbox:
            try:
                gateway = gateway_for(SANDBOX_URL)
            except GatewayError:
                gateway = None
        report = build_faceplates(types, ROOT / "work" / "faceplates" / datetime.now().strftime("%Y%m%d-%H%M%S"), gateway, type_id)
        if report["sandbox"].get("previewUrl"):
            report["sandbox"]["previewUrl"] = report["sandbox"]["previewUrl"].replace(SANDBOX_URL, SANDBOX_PUBLIC_URL)
        return report

    def context() -> dict[str, Any]:
        """What a test bench result was checked against."""
        return {"source": Path(str(workspace.source)).name, "unsaved": bool(workspace.dirty), "commit": git_metadata(ROOT).get("commit", "unknown")[:7]}

    bench_store = ResultStore(testbench_dir or builds_dir.parent / "testbench")
    bench = Runner(bench_store, {
        "build": build,
        "sim": prove,
        "opcua": lambda type_id: prove(type_id, "opcua"),
        "faults": faults,
        "faceplates": lambda target: faceplates(),
    }, context)

    release_slots: dict[str, release.Export] = {}
    release_lock = threading.Lock()

    def release_slot(name: Any) -> release.Export:
        slot = str(name or "a").lower()
        if slot not in {"a", "b"}:
            raise release.ReleaseError("The slot is A or B.")
        with release_lock:
            found = release_slots.get(slot)
        if found is None:
            raise release.ReleaseError(f"Load a file into {slot.upper()} first.")
        return found

    def release_slot_name(body: Any) -> str:
        slot = str((body or {}).get("slot") or "a").lower()
        if slot not in {"a", "b"}:
            raise release.ReleaseError("The slot is A or B.")
        return slot

    def bench_idle() -> None:
        if bench.busy:
            raise EditError("The test bench is running checks on the sandbox and its simulators. Wait for it, or press Stop on the Test bench page.")

    class Handler(BaseHTTPRequestHandler):
        server_version = "dcstudio"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def parse_request(self) -> bool:
            if not super().parse_request():
                return False
            if not loopback_host_header(self.headers.get("Host")):
                self.close_connection = True
                self._error(HTTPStatus.FORBIDDEN, "Open the studio as http://127.0.0.1 or http://localhost.")
                return False
            return True

        def do_GET(self) -> None:
            url = urlparse(self.path)
            asset = static_asset(url.path)
            if asset:
                self._file(*asset)
                return
            route = GET_ROUTES.get(url.path)
            if route is None:
                self._error(HTTPStatus.NOT_FOUND, "Not found.")
                return
            self._answer(route, parse_qs(url.query))

        def do_POST(self) -> None:
            url = urlparse(self.path)
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Send application/json.")
                return
            route = POST_ROUTES.get(url.path)
            length = int(self.headers.get("Content-Length") or 0)
            if length > (route.limit if route else MAX_BODY):
                self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Request is too large.")
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self._error(HTTPStatus.BAD_REQUEST, "Body is not JSON.")
                return
            if route is None:
                self._error(HTTPStatus.NOT_FOUND, "No such graph action." if url.path.startswith("/api/v1/graphs/") else "Not found.")
                return
            self._answer(route, body)

        def _answer(self, route: Route, argument: Any) -> None:
            """Run a route's handler and send its answer, or the error it raised."""
            handler = getattr(self, route.handler)
            try:
                if route.locked:
                    with lock:
                        result = handler(argument)
                        self._json(self._summary(result) if route.summary else result)
                else:
                    self._json(handler(argument))
            except HttpError as exc:
                self._error(exc.status, str(exc))
            except route.errors as exc:
                self._error(HTTPStatus.BAD_REQUEST, str(exc))

        def _summary(self, result: Any = None) -> dict[str, Any]:
            summary = workspace.summary()
            if result is not None:
                summary["import"] = result
            return summary

        def _graphs(self) -> GraphStore:
            return GraphStore(builds_dir.parent / "engineering" / "graphs")

        def _engineering(self) -> EngineeringStore:
            return EngineeringStore(builds_dir.parent / "engineering")

        def _known_types(self) -> set[str]:
            with lock:
                return set(workspace.types())

        def _types(self) -> dict[str, Any]:
            with lock:
                return index_types(copy.deepcopy(workspace.root))

        def _base64(self, body: Any, missing: str) -> bytes:
            """The decoded "data" field of an upload."""
            if not isinstance(body, dict) or not isinstance(body.get("data"), str):
                raise HttpError(HTTPStatus.BAD_REQUEST, missing)
            try:
                return base64.b64decode(body["data"], validate=True)
            except (binascii.Error, ValueError) as exc:
                raise HttpError(HTTPStatus.BAD_REQUEST, "data is not base64.") from exc

        # GET routes. Each runs under the workspace lock and returns the JSON answer.

        def get_workspace(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return {**workspace.summary(), "sandboxUrl": SANDBOX_URL}

        def get_udt_detail(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return workspace.type_detail(arg(query, "id"))

        def get_udt_export(self, query: dict[str, list[str]]) -> Any:
            type_id = arg(query, "id")
            return workspace.export_type(type_id) if type_id else workspace.export()

        def get_oem_sources(self, query: dict[str, list[str]]) -> Any:
            return json.loads(OEM_SOURCES.read_text(encoding="utf-8"))

        def get_library(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return {"files": [{k: v for k, v in item.items() if k != "path"} for item in udt_files(sources)]}

        def get_gateways(self, query: dict[str, list[str]]) -> dict[str, Any]:
            """The gateways the studio may use. Contacts none of them."""
            return {"sandbox": {"name": "sandbox", "label": "Sandbox (this PC)", "url": SANDBOX_URL, "publicUrl": SANDBOX_PUBLIC_URL,
                                "state": "ready" if SANDBOX_TOKEN.exists() else "no token"},
                    "named": [gateway.as_dict() for gateway in gateways.configured()]}

        def get_gateway_providers(self, query: dict[str, list[str]]) -> dict[str, Any]:
            target = arg(query, "url", SANDBOX_URL)
            try:
                return {"url": target, "providers": [p for p in gateway_for(target).providers() if p != "System"]}
            except GatewayError as exc:
                raise HttpError(HTTPStatus.BAD_GATEWAY, str(exc)) from exc

        def get_evidence(self, query: dict[str, list[str]]) -> dict[str, Any]:
            store = self._engineering()
            return {"runs": store.list_runs(), "snapshots": store.list_snapshots()}

        def get_evidence_export(self, query: dict[str, list[str]]) -> dict[str, Any]:
            folder = Path(arg(query, "build")).name
            path = builds_dir / folder
            if not folder or not (path / "manifest.json").is_file():
                raise HttpError(HTTPStatus.NOT_FOUND, "No evidence for that build.")
            return {"name": f"{folder}-evidence.zip", "data": base64.b64encode(export_zip(path)).decode("ascii")}

        def get_graphs(self, query: dict[str, list[str]]) -> dict[str, Any]:
            templates = [{"id": item["id"], "label": item["label"], "generic": True, "synthetic": True} for item in TEMPLATES.values()]
            return {"graphs": self._graphs().list_graphs(), "templates": templates}

        def get_graph(self, query: dict[str, list[str]]) -> dict[str, Any]:
            try:
                graph = self._graphs().load(arg(query, "id"))
            except GraphError as exc:
                raise HttpError(HTTPStatus.NOT_FOUND, str(exc)) from exc
            return {"graph": graph, "findings": validate_graph(graph, set(workspace.types()))}

        def get_graph_compare(self, query: dict[str, list[str]]) -> dict[str, Any]:
            store = self._graphs()
            try:
                return compare_graphs(store.load(arg(query, "left")), store.load(arg(query, "right")))
            except GraphError as exc:
                raise HttpError(HTTPStatus.BAD_REQUEST, str(exc)) from exc

        def get_graph_csv(self, query: dict[str, list[str]]) -> dict[str, Any]:
            try:
                return to_csv(self._graphs().load(arg(query, "id")))
            except GraphError as exc:
                raise HttpError(HTTPStatus.NOT_FOUND, str(exc)) from exc

        def get_reuse_search(self, query: dict[str, list[str]]) -> dict[str, Any]:
            wanted = arg(query, "q")
            return {"query": wanted, "suggestions": reuse_suggestions(index_types(copy.deepcopy(workspace.root)), wanted)}

        def get_impact(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return impact(index_types(copy.deepcopy(workspace.root)), arg(query, "type"))

        def get_build_file(self, query: dict[str, list[str]]) -> Any:
            folder = Path(arg(query, "build")).name
            name = arg(query, "name")
            path = builds_dir / folder / name
            if not folder or Path(name).name != name or not name.endswith(".json") or not path.is_file():
                raise HttpError(HTTPStatus.NOT_FOUND, "No such build file.")
            return json.loads(path.read_text(encoding="utf-8"))

        def get_equipment(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return self._equipment()

        def get_drift(self, query: dict[str, list[str]]) -> dict[str, Any]:
            target = arg(query, "url", SANDBOX_URL)
            provider = arg(query, "provider", "default")
            try:
                export = gateway_for(target).export_tags(provider)
            except GatewayError as exc:
                raise EditError(f"Could not read [{provider}] from {target}: {exc}") from exc
            return {**drift(export, workspace.root), "label": f"[{provider}] on {target}, read only"}

        def get_diff(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return self._diff(arg(query, "against", "source"), arg(query, "path"))

        def get_instance_template(self, query: dict[str, list[str]]) -> dict[str, Any]:
            type_id = arg(query, "id")
            types = workspace.types()
            if type_id not in types:
                raise EditError(f"Unknown UDT type {type_id!r}.")
            return {"name": type_id.split("/")[-1] + "-devices.csv", "csv": template_for(type_id, types)}

        # POST routes that edit the workspace. Each returns what to report as "import", or None.

        def post_edit(self, body: Any) -> dict[str, Any] | None:
            if not isinstance(body, dict):
                raise EditError("Edit must be an object.")
            workspace.last_result = None
            workspace.apply(body)
            return {"edit": workspace.last_result} if workspace.last_result is not None else None

        def post_undo(self, body: Any) -> None:
            workspace.undo()

        def post_redo(self, body: Any) -> None:
            workspace.redo()

        def post_save(self, body: Any) -> None:
            workspace.save()

        def post_addresses_record(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            rows = body.get("rows") if isinstance(body.get("rows"), list) else [body]
            for row in rows:
                workspace.record_address(str(row.get("typeId") or body.get("typeId")), str(row.get("key")), row.get("value"), row.get("source") or {})
            return {"recorded": len(rows)}

        def post_addresses_verify(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            keys = [str(key) for key in body.get("keys") or []]
            if not keys:
                raise EditError("Pick at least one address to sign off.")
            return {"verified": workspace.verify_addresses(str(body.get("typeId")), keys, text(body, "by"), text(body, "note"))}

        def post_git_commit(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            target = library_target(ROOT, text(body, "path"))
            return {"git": commit(ROOT, target, workspace.export(), workspace.addresses.as_dict(), text(body, "message"))}

        def post_equipment_decide(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            entry = decide(equipment_dir, str(body.get("id")), str(body.get("action")), text(body, "by"), text(body, "reason"), body.get("confirmed") is True)
            workspace.definitions = load_library(equipment_dir, recursive=True)
            return {"decision": entry}

        def post_sparkplug(self, body: Any) -> dict[str, Any]:
            result = self._sparkplug(body)
            return result if result.get("preview") else self._summary(result)

        # Other POST routes. Each returns the JSON answer.

        def post_extract(self, body: Any) -> dict[str, Any]:
            data = self._base64(body, "Send {name, data} with data as base64.")
            try:
                return extractor(data, text(body, "name", "document"))
            except extract.ExtractError as exc:
                raise HttpError(HTTPStatus.BAD_GATEWAY, str(exc)) from exc

        def post_snapshot(self, body: Any) -> dict[str, Any]:
            role = str((body or {}).get("role") or "baseline")
            if role not in {"baseline", "candidate"}:
                raise HttpError(HTTPStatus.BAD_REQUEST, "Role must be baseline or candidate.")
            with lock:
                document = workspace.export()
                source = str(workspace.source)
            return self._engineering().save_snapshot(document, source=source, role=role, git=git_metadata(ROOT))

        def post_faceplates(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            if body.get("sandbox", True):
                bench_idle()
            report = faceplates(text(body, "typeId"), bool(body.get("sandbox", True)))
            report["data"] = base64.b64encode(Path(report["zip"]).read_bytes()).decode("ascii")
            return report

        def post_sim_prove(self, body: Any) -> dict[str, Any]:
            bench_idle()
            via = "opcua" if (body or {}).get("via") == "opcua" else ""
            return prove(str((body or {}).get("typeId") or ""), via)

        def get_sim_faults(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return read_faults(sim_dir)

        def post_sim_faults(self, body: Any) -> dict[str, Any]:
            """Leave the Modbus simulator in a fault on purpose, for example to look at a faceplate. Sandbox only."""
            bench_idle()
            body = body or {}
            units = {int(unit): str(mode) for unit, mode in (body.get("units") or {}).items()}
            return write_faults(sim_dir, str(body.get("mode") or "normal"), units, int(body.get("exception") or 4), int(body.get("delayMs") or 5000))

        def post_sim_faults_check(self, body: Any) -> dict[str, Any]:
            bench_idle()
            return faults(str((body or {}).get("typeId") or ""))

        # The Learn page.

        def get_learn_standard(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return standard_preview(workspace.root, arg(query, "id"), workspace.standards)

        # The release checks page.

        def get_release_slots(self, query: dict[str, list[str]]) -> dict[str, Any]:
            with release_lock:
                held = dict(release_slots)
            return {slot: ({**held[slot].summary(), "typeIds": sorted(held[slot].types)} if slot in held else None) for slot in ("a", "b")}

        def post_release_load(self, body: Any) -> dict[str, Any]:
            slot = release_slot_name(body)
            data = self._base64(body, "Send the file as base64 in data.")
            name = Path(str(body.get("name") or "export.json")).name[:120]
            loaded = release.load_export(data, name, str(body.get("provider") or ""))
            del data
            with release_lock:
                release_slots[slot] = loaded
            return self.get_release_slots({})

        def post_release_workspace(self, body: Any) -> dict[str, Any]:
            slot = release_slot_name(body)
            with lock:
                loaded = release.from_workspace(workspace.root, "Working copy (" + Path(str(workspace.source)).name + ")")
            with release_lock:
                release_slots[slot] = loaded
            return self.get_release_slots({})

        def post_release_clear(self, body: Any) -> dict[str, Any]:
            with release_lock:
                release_slots.pop(release_slot_name(body), None)
            return self.get_release_slots({})

        def post_release_check(self, body: Any) -> dict[str, Any]:
            return release.clean_check(release_slot((body or {}).get("slot")))

        def post_release_compare(self, body: Any) -> dict[str, Any]:
            return release.compare(release_slot("a"), release_slot("b"), release.parse_renames((body or {}).get("renames")))

        def post_release_alarms(self, body: Any) -> dict[str, Any]:
            body = body or {}
            other = release_slot("b") if body.get("compare") else None
            return release.alarm_report(release_slot(body.get("slot") or "a"), other, release.parse_renames(body.get("renames")))

        def post_release_points(self, body: Any) -> dict[str, Any]:
            data = self._base64(body, "Send the points list as base64 in data.")
            columns = {k: str(v) for k, v in (body.get("columns") or {}).items() if v}
            try:
                offset = int(body.get("offset") or 0)
            except (TypeError, ValueError) as exc:
                raise release.ReleaseError("The offset is a whole number.") from exc
            return release.points_check(release_slot(body.get("slot")), str(body.get("typeId") or ""), data,
                                        Path(str(body.get("name") or "points.csv")).name, str(body.get("sheet") or ""), columns, offset)

        def post_release_parents(self, body: Any) -> dict[str, Any]:
            data = self._base64(body, "Send the parent type table as base64 in data.")
            columns = {k: str(v) for k, v in (body.get("columns") or {}).items() if v}
            return release.parent_check(release_slot(body.get("slot")), data, Path(str(body.get("name") or "parents.csv")).name,
                                        str(body.get("sheet") or ""), columns)

        # The test bench page.

        def get_testbench(self, query: dict[str, list[str]]) -> dict[str, Any]:
            types = workspace.types()
            return {"checks": BENCH_CHECKS, "libraryChecks": BENCH_LIBRARY_CHECKS, "library": BENCH_LIBRARY,
                    "source": Path(str(workspace.source)).name, "unsaved": bool(workspace.dirty),
                    "rows": bench_rows(types), "latest": bench_store.latest(), "runner": bench.status(),
                    "sandboxUrl": SANDBOX_PUBLIC_URL, "note": BENCH_NOTE}

        def get_testbench_history(self, query: dict[str, list[str]]) -> dict[str, Any]:
            return {"history": bench_store.history(arg(query, "target"), arg(query, "check"))}

        def get_testbench_run(self, query: dict[str, list[str]]) -> dict[str, Any]:
            found = bench_store.run(arg(query, "id"))
            if found is None:
                raise HttpError(HTTPStatus.NOT_FOUND, "No such test bench result.")
            return found

        def get_testbench_status(self, query: dict[str, list[str]]) -> dict[str, Any]:
            try:
                gateway, problem = gateway_for(SANDBOX_URL), ""
            except GatewayError as exc:
                gateway, problem = None, str(exc)
            return {**bench_services(gateway, problem, sim_dir, bench_store), "runner": bench.status(), "sandboxUrl": SANDBOX_PUBLIC_URL}

        def post_testbench_run(self, body: Any) -> dict[str, Any]:
            """Queue checks: {"jobs": [{"target": a UDT id, or "" for the whole library, "check": id}]}. Checks that do not apply are left out."""
            jobs = as_dict(body).get("jobs")
            if not isinstance(jobs, list) or not jobs:
                raise ValueError("Send {jobs: [{target, check}]}.")
            types = self._types()
            wanted = []
            for job in jobs:
                job = as_dict(job)
                target, check = str(job.get("target") or ""), str(job.get("check") or "")
                if target != BENCH_LIBRARY and target not in types:
                    raise ValueError(f"No UDT {target!r} is open in the studio.")
                if check in bench_applicable(types, target):
                    wanted.append((target, check))
            if not wanted:
                raise ValueError("None of those checks apply to those UDTs.")
            return bench.submit(wanted)

        def post_testbench_stop(self, body: Any) -> dict[str, Any]:
            return bench.stop()

        # Graph routes. Most answer with the graph and its findings.

        def _checked(self, graph: dict[str, Any]) -> dict[str, Any]:
            return {"graph": graph, "findings": validate_graph(graph)}

        def post_graph_create(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            return self._checked(self._graphs().create(text(body, "id"), text(body, "role", "candidate")))

        def post_graph_op(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            return self._checked(self._graphs().apply(text(body, "id"), body.get("op") if isinstance(body.get("op"), dict) else {}))

        def post_graph_undo(self, body: Any) -> dict[str, Any]:
            return self._checked(self._graphs().undo(text(as_dict(body), "id")))

        def post_graph_redo(self, body: Any) -> dict[str, Any]:
            return self._checked(self._graphs().redo(text(as_dict(body), "id")))

        def post_graph_clone(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            return self._checked(self._graphs().clone(text(body, "id"), text(body, "newId")))

        def post_graph_import(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            return self._checked(self._graphs().import_graph(body.get("document") if isinstance(body.get("document"), dict) else {}))

        def post_graph_template(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            return self._checked(self._graphs().instantiate(text(body, "id"), text(body, "template"), text(body, "prefix")))

        def post_graph_validate(self, body: Any) -> dict[str, Any]:
            store = self._graphs()
            graph = store.load(text(as_dict(body), "id"))
            findings = validate_graph(graph, self._known_types())
            state = "validation_failed" if any(item["status"] == "failed" for item in findings) else "review_required"
            run_id = f"graph-{graph['id']}-v{graph['version']}-{datetime.now().strftime('%H%M%S%f')}"
            self._engineering().record_run({
                "format": "dcstudio-engineering/1",
                "id": run_id,
                "builtAt": datetime.now().isoformat(timespec="seconds"),
                "state": state,
                "stateLabel": "Validation failed" if state == "validation_failed" else "Review required",
                "typeCount": len(graph.get("nodes") or []),
                "checksum": None,
                "git": git_metadata(ROOT),
                "folder": str(store.folder),
                "graph": graph["id"],
                "checks": [{"id": "graph", "status": "fail" if state == "validation_failed" else "warn", "summary": f"{sum(1 for item in findings if item['status'] == 'failed')} graph error(s)."}],
            })
            return {"graph": graph, "findings": findings, "evidence": run_id}

        def post_graph_generate(self, body: Any) -> dict[str, Any]:
            graph = self._graphs().load(text(as_dict(body), "id"))
            return generate_instances(graph, self._known_types())

        def post_graph_ocr(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            data = self._base64(body, "Send {name, data} with data as base64.")
            name = Path(text(body, "name", "document")).name
            try:
                read = extractor(data, name)
            except extract.ExtractError as exc:
                raise HttpError(HTTPStatus.BAD_GATEWAY, str(exc)) from exc
            proposal = propose_graph(read.get("pages") or [], self._known_types(), name)
            proposal["sha256"] = read.get("sha256") or ""
            proposal["pageCount"] = len(read.get("pages") or [])
            return proposal

        def post_graph_ocr_demo(self, body: Any) -> dict[str, Any]:
            proposal = propose_graph([{"page": 1, "text": OCR_DEMO_TEXT}], self._known_types(), OCR_DEMO_SOURCE)
            proposal.update(sha256="", pageCount=1, synthetic=True, text=OCR_DEMO_TEXT)
            return proposal

        def post_graph_from_ocr(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            built = build_ocr_graph(text(body, "id"), body.get("picked") if isinstance(body.get("picked"), dict) else {}, text(body, "source", "document"), text(body, "sha256"))
            graph = self._graphs().save_new(built["graph"])
            return {"graph": graph, "findings": validate_graph(graph, self._known_types()), "skipped": built["skipped"]}

        def _export_table(self, body: Any) -> tuple[bytes, str, list[dict[str, str]]]:
            body = as_dict(body)
            data = self._base64(body, "Send {name, data} with data as base64.")
            name = Path(text(body, "name", "export.csv")).name
            return data, name, read_export_rows(data, name)

        def post_graph_table_columns(self, body: Any) -> dict[str, Any]:
            _, name, rows = self._export_table(body)
            headers = export_columns(rows)
            fields = [{"id": key, "label": EXPORT_LABELS[key]} for key in EXPORT_FIELDS]
            return {"name": name, "rows": len(rows), "columns": headers, "sample": rows[:5], "mapping": guess_export_mapping(headers), "fields": fields}

        def post_graph_table(self, body: Any) -> dict[str, Any]:
            data, name, rows = self._export_table(body)
            mapping = {key: str(value) for key, value in (as_dict(body).get("mapping") or {}).items() if key in EXPORT_FIELDS and value}
            proposal = propose_from_export(rows, mapping, self._known_types(), name)
            proposal["sha256"] = hashlib.sha256(data).hexdigest()
            proposal["pageCount"] = len(rows)
            return proposal

        # Helpers the routes above share.

        def _import(self, body: Any) -> dict[str, Any]:
            if not isinstance(body, dict) or "document" not in body:
                raise EditError("Send {name, mode, document}.")
            name = Path(str(body.get("name") or "import.json")).name
            result = workspace.import_document(body["document"], str(body.get("mode") or "merge"), name)
            imports_dir.mkdir(parents=True, exist_ok=True)
            (imports_dir / (name if name.lower().endswith(".json") else name + ".json")).write_text(
                json.dumps(body["document"], indent=2) + "\n", encoding="utf-8"
            )
            return result

        def _load(self, body: Any) -> dict[str, Any]:
            wanted = body.get("id") if isinstance(body, dict) else None
            item = next((item for item in udt_files(sources) if item["id"] == wanted), None)
            if item is None:
                raise EditError(f"{wanted!r} is not in the UDT library.")
            try:
                document = json.loads(Path(item["path"]).read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise EditError(f"{item['name']} is not valid JSON: {exc}") from exc
            return workspace.import_document(document, str(body.get("mode") or "merge"), item["name"])

        def _keep_import(self, name: str, document: Any) -> None:
            imports_dir.mkdir(parents=True, exist_ok=True)
            (imports_dir / name).write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

        def _import_backup(self, body: Any) -> dict[str, Any]:
            if not isinstance(body, dict) or not isinstance(body.get("data"), str):
                raise EditError("Send {name, data, mode} with data as base64.")
            try:
                data = base64.b64decode(body["data"], validate=True)
                providers = read_backup_types(data)
            except (binascii.Error, ValueError) as exc:
                raise EditError(str(exc) if isinstance(exc, BackupError) else "data is not base64.") from exc
            names = [name for name in providers if name != "System"]
            if not names:
                raise EditError("The backup has no UDT definitions outside the System provider.")
            provider = body.get("provider") or ("default" if "default" in names else names[0])
            if provider not in providers:
                raise EditError(f"The backup has no UDTs in provider {provider!r}. It has: {', '.join(names)}.")
            stem = Path(str(body.get("name") or "backup.gwbk")).stem
            result = workspace.import_document(providers[provider], str(body.get("mode") or "merge"), f"{stem}.gwbk [{provider}]")
            self._keep_import(f"{stem}.{provider}.udts.json", providers[provider])
            return {**result, "provider": provider, "providers": names}

        def _pull(self, body: Any) -> dict[str, Any]:
            body = body if isinstance(body, dict) else {}
            target = str(body.get("url") or SANDBOX_URL)
            provider = str(body.get("provider") or "default")
            try:
                export = gateway_for(target).export_tags(provider)
            except GatewayError as exc:
                raise EditError(f"Could not read [{provider}] from {target}: {exc}") from exc
            types_only = {"name": "_types_", "tagType": "Folder", "tags": next((n.get("tags", []) for n in export.get("tags", []) if n.get("name") == "_types_"), [])}
            result = workspace.import_document(types_only, str(body.get("mode") or "merge"), f"{target} [{provider}]")
            self._keep_import(f"gateway-{provider}.udts.json", types_only)
            return {**result, "provider": provider}

        def _build(self, body: Any) -> dict[str, Any]:
            body = as_dict(body)
            if body.get("sandbox", True):
                bench_idle()
            return build(str(body.get("typeId") or ""), bool(body.get("sandbox", True)))

        def _diff(self, against: str, path: str) -> dict[str, Any]:
            source = Path(str(workspace.source)).resolve()
            suggested = source.relative_to(ROOT).as_posix() if (ROOT / "library").resolve() in source.parents else f"library/udts/{source.stem}.json"
            if against == "saved":
                if not workspace.save_path.exists():
                    raise EditError("Nothing has been saved yet.")
                before, label = load_document(workspace.save_path), f"last save ({workspace.save_path.name})"
            elif against == "repo":
                target = library_target(ROOT, path or suggested)
                text = head_text(ROOT, target)
                if text is None:
                    return {"against": against, "label": f"{target.relative_to(ROOT).as_posix()} is not committed yet", "changes": [], "summary": {}, "repoPath": path or suggested, "new": True}
                before, label = parse_document(json.loads(text)), f"last commit of {target.relative_to(ROOT).as_posix()}"
            else:
                before, label = load_document(workspace.source), f"the file it started from ({source.name})"
            changes = diff_documents(before, workspace.root)
            return {"against": against, "label": label, "changes": changes[:2000], "summary": summarize(changes), "repoPath": path or suggested}

        def _sparkplug(self, body: Any) -> dict[str, Any]:
            if not isinstance(body, dict):
                raise EditError("Send {document or data, udtName, parent, folder}.")
            document = body.get("document")
            if document is None:
                try:
                    document = json.loads(base64.b64decode(str(body.get("data") or ""), validate=True).decode("utf-8-sig"))
                except (binascii.Error, ValueError) as exc:
                    raise EditError("The birth message is not JSON. Decode the Sparkplug payload to JSON first, for example with MQTT Explorer.") from exc
            try:
                metrics = read_metrics(document)
                name = str(body.get("udtName") or "").strip()
                if not name:
                    raise EditError("Give the new UDT a name, for example UPS_MQTT_Eaton9PX.")
                plan = plan_udt(metrics, name, str(body.get("parent") or ""), workspace.types())
            except SparkplugError as exc:
                raise EditError(str(exc)) from exc
            folder = str(body.get("folder") or "").strip("/")
            plan["typeId"] = f"{folder}/{name}" if folder else name
            if body.get("preview"):
                return {**plan, "preview": True}
            imported = workspace.import_document(as_document(plan["node"], folder), "merge", f"Sparkplug birth {name}")
            if not imported["added"]:
                raise EditError(f"{plan['typeId']} already exists. Pick another name.")
            return {k: v for k, v in plan.items() if k != "node"}

        def _equipment(self) -> dict[str, Any]:
            types = workspace.types()
            matched: dict[str, list[str]] = {}
            for type_id in types:
                result = match_type(type_id, effective_node(types, type_id), workspace.definitions) if workspace.definitions else None
                if result and result.classification == "exact_match" and result.definition_id:
                    matched.setdefault(result.definition_id, []).append(type_id)
            log = history(equipment_dir)
            return {
                "definitions": [
                    {
                        "id": item.id,
                        "name": item.name,
                        "description": item.description,
                        "family": item.family,
                        "version": item.version,
                        "status": item.approval_status,
                        "points": [{"name": p.name, "dataType": p.data_type, "unit": p.unit, "required": p.required} for p in item.points],
                        "matches": matched.get(item.id, []),
                        "last": next((entry for entry in reversed(log) if entry["definition"] == item.id), None),
                    }
                    for item in sorted(workspace.definitions, key=lambda d: (d.family, d.id))
                ],
                "history": log[-50:],
            }

        def _instances(self, body: Any) -> dict[str, Any]:
            if not isinstance(body, dict) or not isinstance(body.get("data"), str):
                raise EditError("Send {name, data} with data as base64.")
            try:
                data = base64.b64decode(body["data"], validate=True)
            except (binascii.Error, ValueError) as exc:
                raise EditError("data is not base64.") from exc
            name = Path(str(body.get("name") or "devices.csv")).name
            rows = read_table(data, name)
            with lock:
                types = workspace.types()
                root = copy.deepcopy(workspace.root)
            plan = plan_instances(rows, types)
            out = builds_dir.parent / "instances"
            out.mkdir(parents=True, exist_ok=True)
            target = out / (Path(name).stem + ".tags.json")
            target.write_text(json.dumps(plan["tags"], indent=2) + "\n", encoding="utf-8")
            plan["file"] = str(target)
            plan["sandbox"] = {"status": "skipped", "summary": "Not asked to check in the sandbox."}
            if body.get("sandbox") and plan["instanceCount"]:
                try:
                    plan["sandbox"] = sandbox_check(plan, root, types, gateway_for(SANDBOX_URL))
                except GatewayError as exc:
                    plan["sandbox"] = {"status": "skipped", "summary": f"Sandbox not checked: {exc}"}
            return plan

        def _mib(self, body: Any) -> dict[str, Any]:
            files = body.get("files") if isinstance(body, dict) else None
            if not isinstance(files, list) or not files:
                raise MibError("Send {typeId, files: [{name, data}]} with data as base64.")
            decoded = []
            for item in files:
                try:
                    decoded.append((str(item.get("name") or "mib.txt")[:120], base64.b64decode(item.get("data") or "", validate=True)))
                except (binascii.Error, ValueError, AttributeError) as exc:
                    raise MibError("A file's data is not base64.") from exc
            parsed = parse_mib(decoded)
            with lock:
                types = index_types(copy.deepcopy(workspace.root))
            return {
                "modules": parsed["modules"], "unresolved": parsed["unresolved"], "objects": len(parsed["objects"]),
                "rows": suggest_oids(types, str(body.get("typeId") or ""), parsed),
            }

        def _file(self, path: Path, content_type: str) -> None:
            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
            data = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _error(self, status: HTTPStatus, message: str) -> None:
            self._json({"error": message}, status)

    return Handler


def build_server(
    source: Path,
    save: Path | None,
    port: int,
    library: Path = LIBRARY,
    sources: list[tuple[str, Path, str]] = UDT_SOURCES,
    imports_dir: Path | None = None,
    extractor: Callable[[bytes, str], dict[str, Any]] = extract.extract,
    autosave: float = 0,
    gateway_for: Callable[[str], SandboxGateway] = sandbox_gateway,
    builds_dir: Path = BUILDS,
    host: str = "127.0.0.1",
) -> tuple[ThreadingHTTPServer, Workspace]:
    if host not in LOOPBACK and not IN_CONTAINER:
        raise ValueError("The studio listens on this PC only. Another address is allowed only inside its Docker container, which publishes the port on 127.0.0.1.")
    save_path = save or (ROOT / "work" / f"{source.stem}.edited.json")
    if save_path.resolve() == source.resolve():
        raise ValueError("The editor does not overwrite the source export. Choose another --save path.")
    workspace = Workspace(source, save_path, load_library(library, recursive=True), load_standards(STANDARDS))
    lock = threading.Lock()
    handler = make_handler(workspace, sources, imports_dir or ROOT / "work" / "imports", extractor, lock, gateway_for, builds_dir, library)
    server = EditorServer((host, port), handler)
    if autosave > 0:
        start_autosave(workspace, lock, autosave)
    return server, workspace


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dcstudio-editor")
    parser.add_argument("source", type=Path, nargs="?", default=ROOT / "library" / "udts" / "datacenter-all.json")
    parser.add_argument("--save", type=Path)
    parser.add_argument("--port", type=int, default=8420)
    parser.add_argument("--host", default=os.environ.get("DCSTUDIO_HOST", "127.0.0.1"), help="Only inside the Docker container may this be anything but 127.0.0.1.")
    parser.add_argument("--autosave", type=float, default=120, help="Seconds between automatic saves of unsaved edits. 0 turns it off.")
    args = parser.parse_args(argv)
    server, workspace = build_server(args.source, args.save, args.port, autosave=args.autosave, host=args.host)
    print(f"UDT editor on http://127.0.0.1:{server.server_address[1]}/" + (" (inside Docker; open it from this PC)" if IN_CONTAINER else ""))
    print(f"Loaded {workspace.loaded_from}. Saves go to {workspace.save_path}.")
    print("Only Verify & build and Pull contact a gateway, and only one on this PC.")
    if args.autosave > 0:
        print(f"Unsaved edits are saved every {args.autosave:g} seconds.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
