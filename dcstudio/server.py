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
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from dcstudio import extract
from dcstudio.addresses import AddressError
from dcstudio.approvals import ApprovalError, decide, history
from dcstudio.diff import diff_documents, summarize
from dcstudio.drift import drift
from dcstudio.mib import MibError, parse as parse_mib, suggest as suggest_oids
from dcstudio.perspective import build as build_faceplates
from dcstudio.sim import SimError, prove as prove_with_simulator
from dcstudio.standards import load_standards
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
from dcstudio.workspace import EditError, Workspace


ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
# The pages' style sheets and scripts: /css/<name>.css and /js/<name>.js, plain names only.
ASSET = re.compile(r"/(css|js)/([a-z0-9-]+)\.(css|js)")
ASSET_TYPES = {"css": "text/css; charset=utf-8", "js": "text/javascript; charset=utf-8"}


def static_asset(path: str) -> tuple[Path, str] | None:
    """The file behind an asset URL, or None. Only static/css/*.css and static/js/*.js are served."""
    found = ASSET.fullmatch(path)
    if not found or found.group(1) != found.group(3):
        return None
    file = STATIC / found.group(1) / (found.group(2) + "." + found.group(3))
    return (file, ASSET_TYPES[found.group(3)]) if file.is_file() else None
LIBRARY = ROOT / "library" / "equipment"
STANDARDS = ROOT / "library" / "standards"
SIM_REGISTERS = ROOT / "work" / "sim" / "modbus-registers.json"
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


def udt_files(sources: list[tuple[str, Path, str]] = UDT_SOURCES) -> list[dict[str, str]]:
    found = []
    for group, folder, pattern in sources:
        if folder.is_dir():
            for path in sorted(folder.glob(pattern)):
                found.append({"group": group, "name": str(path.relative_to(folder)), "id": f"{group}:{path.relative_to(folder).as_posix()}", "path": str(path)})
    return found


def sandbox_gateway(url: str = SANDBOX_URL, token_file: Path = SANDBOX_TOKEN, timeout: float = 120) -> SandboxGateway:
    """A client for a gateway on this machine. SandboxGateway refuses any other host."""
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
) -> type[BaseHTTPRequestHandler]:
    lock = lock or threading.Lock()
    equipment_dir = equipment_dir or LIBRARY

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
            if url.path in {"/", "/index.html"}:
                self._file(STATIC / "index.html", "text/html; charset=utf-8")
                return
            if url.path == "/logo.png":
                self._file(STATIC / "logo.png", "image/png")
                return
            if url.path == "/graph.html":
                self._file(STATIC / "graph.html", "text/html; charset=utf-8")
                return
            asset = static_asset(url.path)
            if asset:
                self._file(*asset)
                return
            with lock:
                try:
                    if url.path == "/api/v1/workspace":
                        self._json({**workspace.summary(), "sandboxUrl": SANDBOX_URL})
                    elif url.path == "/api/v1/udts/detail":
                        type_id = parse_qs(url.query).get("id", [""])[0]
                        self._json(workspace.type_detail(type_id))
                    elif url.path == "/api/v1/udts/export":
                        type_id = parse_qs(url.query).get("id", [""])[0]
                        self._json(workspace.export_type(type_id) if type_id else workspace.export())
                    elif url.path == "/api/v1/oem/sources":
                        self._json(json.loads(OEM_SOURCES.read_text(encoding="utf-8")))
                    elif url.path == "/api/v1/library":
                        self._json({"files": [{k: v for k, v in item.items() if k != "path"} for item in udt_files(sources)]})
                    elif url.path == "/api/v1/gateway/providers":
                        target = parse_qs(url.query).get("url", [SANDBOX_URL])[0]
                        try:
                            self._json({"url": target, "providers": [p for p in gateway_for(target).providers() if p != "System"]})
                        except GatewayError as exc:
                            self._error(HTTPStatus.BAD_GATEWAY, str(exc))
                    elif url.path == "/api/v1/evidence":
                        store = EngineeringStore(builds_dir.parent / "engineering")
                        self._json({"runs": store.list_runs(), "snapshots": store.list_snapshots()})
                    elif url.path == "/api/v1/evidence/export":
                        folder = Path(parse_qs(url.query).get("build", [""])[0]).name
                        path = builds_dir / folder
                        if not folder or not (path / "manifest.json").is_file():
                            self._error(HTTPStatus.NOT_FOUND, "No evidence for that build.")
                        else:
                            payload = export_zip(path)
                            self._json({"name": f"{folder}-evidence.zip", "data": base64.b64encode(payload).decode("ascii")})
                    elif url.path == "/api/v1/graphs":
                        self._json({"graphs": GraphStore(builds_dir.parent / "engineering" / "graphs").list_graphs(), "templates": [{"id": item["id"], "label": item["label"], "generic": True, "synthetic": True} for item in TEMPLATES.values()]})
                    elif url.path == "/api/v1/graphs/one":
                        graph_id = parse_qs(url.query).get("id", [""])[0]
                        try:
                            graph = GraphStore(builds_dir.parent / "engineering" / "graphs").load(graph_id)
                        except GraphError as exc:
                            self._error(HTTPStatus.NOT_FOUND, str(exc))
                            return
                        self._json({"graph": graph, "findings": validate_graph(graph, set(workspace.types()))})
                    elif url.path == "/api/v1/graphs/compare":
                        query = parse_qs(url.query)
                        store = GraphStore(builds_dir.parent / "engineering" / "graphs")
                        try:
                            self._json(compare_graphs(store.load(query.get("left", [""])[0]), store.load(query.get("right", [""])[0])))
                        except GraphError as exc:
                            self._error(HTTPStatus.BAD_REQUEST, str(exc))
                    elif url.path == "/api/v1/graphs/csv":
                        graph_id = parse_qs(url.query).get("id", [""])[0]
                        try:
                            self._json(to_csv(GraphStore(builds_dir.parent / "engineering" / "graphs").load(graph_id)))
                        except GraphError as exc:
                            self._error(HTTPStatus.NOT_FOUND, str(exc))
                    elif url.path == "/api/v1/engineering/search":
                        query = parse_qs(url.query).get("q", [""])[0]
                        types = index_types(copy.deepcopy(workspace.root))
                        self._json({"query": query, "suggestions": reuse_suggestions(types, query)})
                    elif url.path == "/api/v1/engineering/impact":
                        type_id = parse_qs(url.query).get("type", [""])[0]
                        types = index_types(copy.deepcopy(workspace.root))
                        self._json(impact(types, type_id))
                    elif url.path == "/api/v1/build/file":
                        query = parse_qs(url.query)
                        folder = Path(query.get("build", [""])[0]).name
                        name = query.get("name", [""])[0]
                        path = builds_dir / folder / name
                        if not folder or Path(name).name != name or not name.endswith(".json") or not path.is_file():
                            self._error(HTTPStatus.NOT_FOUND, "No such build file.")
                        else:
                            self._json(json.loads(path.read_text(encoding="utf-8")))
                    elif url.path == "/api/v1/equipment":
                        self._json(self._equipment())
                    elif url.path == "/api/v1/drift":
                        query = parse_qs(url.query)
                        target = query.get("url", [SANDBOX_URL])[0]
                        provider = query.get("provider", ["default"])[0]
                        try:
                            export = gateway_for(target).export_tags(provider)
                        except GatewayError as exc:
                            raise EditError(f"Could not read [{provider}] from {target}: {exc}") from exc
                        self._json({**drift(export, workspace.root), "label": f"[{provider}] on {target}, read only"})
                    elif url.path == "/api/v1/diff":
                        query = parse_qs(url.query)
                        self._json(self._diff(query.get("against", ["source"])[0], query.get("path", [""])[0]))
                    elif url.path == "/api/v1/instances/template":
                        type_id = parse_qs(url.query).get("id", [""])[0]
                        types = workspace.types()
                        if type_id not in types:
                            raise EditError(f"Unknown UDT type {type_id!r}.")
                        self._json({"name": type_id.split("/")[-1] + "-devices.csv", "csv": template_for(type_id, types)})
                    else:
                        self._error(HTTPStatus.NOT_FOUND, "Not found.")
                except (EditError, BulkError, RepoError) as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))

        def do_POST(self) -> None:
            url = urlparse(self.path)
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Send application/json.")
                return
            length = int(self.headers.get("Content-Length") or 0)
            limit = MAX_BACKUP_UPLOAD if url.path == "/api/v1/import-backup" else MAX_UPLOAD if url.path in {"/api/v1/import", "/api/v1/extract", "/api/v1/instances", "/api/v1/sparkplug", "/api/v1/mib", "/api/v1/graphs/ocr", "/api/v1/graphs/table-columns", "/api/v1/graphs/table"} else MAX_BODY
            if length > limit:
                self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Request is too large.")
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self._error(HTTPStatus.BAD_REQUEST, "Body is not JSON.")
                return
            if url.path == "/api/v1/extract":
                self._extract(body)
                return
            if url.path.startswith("/api/v1/graphs/"):
                self._graph(url.path.rsplit("/", 1)[-1], body if isinstance(body, dict) else {})
                return
            if url.path == "/api/v1/engineering/snapshot":
                role = str((body or {}).get("role") or "baseline")
                if role not in {"baseline", "candidate"}:
                    self._error(HTTPStatus.BAD_REQUEST, "Role must be baseline or candidate.")
                    return
                with lock:
                    document = workspace.export()
                    source = str(workspace.source)
                try:
                    saved = EngineeringStore(builds_dir.parent / "engineering").save_snapshot(document, source=source, role=role, git=git_metadata(ROOT))
                except (ValueError, FileExistsError) as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))
                    return
                self._json(saved)
                return
            if url.path == "/api/v1/build":
                try:
                    self._json(self._build(body))
                except EditError as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            if url.path == "/api/v1/instances":
                try:
                    self._json(self._instances(body))
                except (EditError, BulkError) as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            if url.path == "/api/v1/mib":
                try:
                    self._json(self._mib(body))
                except MibError as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            if url.path == "/api/v1/faceplates":
                body = body if isinstance(body, dict) else {}
                with lock:
                    types = index_types(copy.deepcopy(workspace.root))
                gateway = None
                if body.get("sandbox", True):
                    try:
                        gateway = gateway_for(SANDBOX_URL)
                    except GatewayError:
                        gateway = None
                try:
                    report = build_faceplates(types, ROOT / "work" / "faceplates" / datetime.now().strftime("%Y%m%d-%H%M%S"), gateway, str(body.get("typeId") or ""))
                except ValueError as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))
                    return
                if report["sandbox"].get("previewUrl"):
                    report["sandbox"]["previewUrl"] = report["sandbox"]["previewUrl"].replace(SANDBOX_URL, SANDBOX_PUBLIC_URL)
                report["data"] = base64.b64encode(Path(report["zip"]).read_bytes()).decode("ascii")
                self._json(report)
                return
            if url.path == "/api/v1/sim/prove":
                try:
                    with lock:
                        root = copy.deepcopy(workspace.root)
                    types = index_types(root)
                    try:
                        gateway = gateway_for(SANDBOX_URL)
                    except GatewayError as exc:
                        raise EditError(f"Sandbox not reachable: {exc}") from exc
                    self._json(prove_with_simulator(root, types, str((body or {}).get("typeId") or ""), gateway, SIM_REGISTERS))
                except (EditError, SimError) as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            with lock:
                try:
                    result = None
                    if url.path == "/api/v1/udts/edit":
                        if not isinstance(body, dict):
                            raise EditError("Edit must be an object.")
                        workspace.last_result = None
                        workspace.apply(body)
                        if workspace.last_result is not None:
                            result = {"edit": workspace.last_result}
                    elif url.path == "/api/v1/undo":
                        workspace.undo()
                    elif url.path == "/api/v1/redo":
                        workspace.redo()
                    elif url.path == "/api/v1/save":
                        workspace.save()
                    elif url.path == "/api/v1/import":
                        result = self._import(body)
                    elif url.path == "/api/v1/library/load":
                        result = self._load(body)
                    elif url.path == "/api/v1/import-backup":
                        result = self._import_backup(body)
                    elif url.path == "/api/v1/gateway/pull":
                        result = self._pull(body)
                    elif url.path == "/api/v1/addresses/record":
                        body = body if isinstance(body, dict) else {}
                        rows = body.get("rows") if isinstance(body.get("rows"), list) else [body]
                        for row in rows:
                            workspace.record_address(str(row.get("typeId") or body.get("typeId")), str(row.get("key")), row.get("value"), row.get("source") or {})
                        result = {"recorded": len(rows)}
                    elif url.path == "/api/v1/sparkplug":
                        result = self._sparkplug(body)
                        if result.get("preview"):
                            self._json(result)
                            return
                    elif url.path == "/api/v1/git/commit":
                        body = body if isinstance(body, dict) else {}
                        target = library_target(ROOT, str(body.get("path") or ""))
                        result = {"git": commit(ROOT, target, workspace.export(), workspace.addresses.as_dict(), str(body.get("message") or ""))}
                    elif url.path == "/api/v1/equipment/decide":
                        body = body if isinstance(body, dict) else {}
                        entry = decide(equipment_dir, str(body.get("id")), str(body.get("action")), str(body.get("by") or ""), str(body.get("reason") or ""), body.get("confirmed") is True)
                        workspace.definitions = load_library(equipment_dir, recursive=True)
                        result = {"decision": entry}
                    elif url.path == "/api/v1/addresses/verify":
                        body = body if isinstance(body, dict) else {}
                        keys = [str(key) for key in body.get("keys") or []]
                        if not keys:
                            raise EditError("Pick at least one address to sign off.")
                        result = {"verified": workspace.verify_addresses(str(body.get("typeId")), keys, str(body.get("by") or ""), str(body.get("note") or ""))}
                    else:
                        self._error(HTTPStatus.NOT_FOUND, "Not found.")
                        return
                    summary = workspace.summary()
                    if result is not None:
                        summary["import"] = result
                    self._json(summary)
                except (EditError, AddressError, ApprovalError, RepoError) as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))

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

        def _graph(self, action: str, body: dict[str, Any]) -> None:
            store = GraphStore(builds_dir.parent / "engineering" / "graphs")
            try:
                if action == "create":
                    graph = store.create(str(body.get("id") or ""), str(body.get("role") or "candidate"))
                elif action == "op":
                    graph = store.apply(str(body.get("id") or ""), body.get("op") if isinstance(body.get("op"), dict) else {})
                elif action == "undo":
                    graph = store.undo(str(body.get("id") or ""))
                elif action == "redo":
                    graph = store.redo(str(body.get("id") or ""))
                elif action == "clone":
                    graph = store.clone(str(body.get("id") or ""), str(body.get("newId") or ""))
                elif action == "import":
                    graph = store.import_graph(body.get("document") if isinstance(body.get("document"), dict) else {})
                elif action == "template":
                    graph = store.instantiate(str(body.get("id") or ""), str(body.get("template") or ""), str(body.get("prefix") or ""))
                elif action == "validate":
                    graph = store.load(str(body.get("id") or ""))
                    with lock:
                        known = set(workspace.types())
                    findings = validate_graph(graph, known)
                    state = "validation_failed" if any(item["status"] == "failed" for item in findings) else "review_required"
                    run_id = f"graph-{graph['id']}-v{graph['version']}-{datetime.now().strftime('%H%M%S%f')}"
                    EngineeringStore(builds_dir.parent / "engineering").record_run({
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
                    self._json({"graph": graph, "findings": findings, "evidence": run_id})
                    return
                elif action == "ocr":
                    if not isinstance(body.get("data"), str):
                        self._error(HTTPStatus.BAD_REQUEST, "Send {name, data} with data as base64.")
                        return
                    try:
                        data = base64.b64decode(body["data"], validate=True)
                    except (binascii.Error, ValueError):
                        self._error(HTTPStatus.BAD_REQUEST, "data is not base64.")
                        return
                    name = Path(str(body.get("name") or "document")).name
                    try:
                        read = extractor(data, name)
                    except extract.ExtractError as exc:
                        self._error(HTTPStatus.BAD_GATEWAY, str(exc))
                        return
                    with lock:
                        known = set(workspace.types())
                    proposal = propose_graph(read.get("pages") or [], known, name)
                    proposal["sha256"] = read.get("sha256") or ""
                    proposal["pageCount"] = len(read.get("pages") or [])
                    self._json(proposal)
                    return
                elif action in {"table-columns", "table"}:
                    if not isinstance(body.get("data"), str):
                        self._error(HTTPStatus.BAD_REQUEST, "Send {name, data} with data as base64.")
                        return
                    try:
                        data = base64.b64decode(body["data"], validate=True)
                    except (binascii.Error, ValueError):
                        self._error(HTTPStatus.BAD_REQUEST, "data is not base64.")
                        return
                    name = Path(str(body.get("name") or "export.csv")).name
                    try:
                        rows = read_export_rows(data, name)
                        if action == "table-columns":
                            headers = export_columns(rows)
                            self._json({"name": name, "rows": len(rows), "columns": headers, "sample": rows[:5], "mapping": guess_export_mapping(headers), "fields": [{"id": key, "label": EXPORT_LABELS[key]} for key in EXPORT_FIELDS]})
                            return
                        mapping = {key: str(value) for key, value in (body.get("mapping") or {}).items() if key in EXPORT_FIELDS and value}
                        with lock:
                            known = set(workspace.types())
                        proposal = propose_from_export(rows, mapping, known, name)
                    except BulkError as exc:
                        self._error(HTTPStatus.BAD_REQUEST, str(exc))
                        return
                    proposal["sha256"] = hashlib.sha256(data).hexdigest()
                    proposal["pageCount"] = len(rows)
                    self._json(proposal)
                    return
                elif action == "ocr-demo":
                    with lock:
                        known = set(workspace.types())
                    proposal = propose_graph([{"page": 1, "text": OCR_DEMO_TEXT}], known, OCR_DEMO_SOURCE)
                    proposal.update(sha256="", pageCount=1, synthetic=True, text=OCR_DEMO_TEXT)
                    self._json(proposal)
                    return
                elif action == "from-ocr":
                    built = build_ocr_graph(str(body.get("id") or ""), body.get("picked") if isinstance(body.get("picked"), dict) else {}, str(body.get("source") or "document"), str(body.get("sha256") or ""))
                    graph = store.save_new(built["graph"])
                    with lock:
                        known = set(workspace.types())
                    self._json({"graph": graph, "findings": validate_graph(graph, known), "skipped": built["skipped"]})
                    return
                elif action == "generate":
                    graph = store.load(str(body.get("id") or ""))
                    with lock:
                        known = set(workspace.types())
                    self._json(generate_instances(graph, known))
                    return
                else:
                    self._error(HTTPStatus.NOT_FOUND, "No such graph action.")
                    return
            except GraphError as exc:
                self._error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._json({"graph": graph, "findings": validate_graph(graph)})

        def _build(self, body: Any) -> dict[str, Any]:
            body = body if isinstance(body, dict) else {}
            type_id = body.get("typeId") or ""
            with lock:
                document = workspace.export_type(type_id) if type_id else workspace.export()
                label = type_id.split("/")[-1] if type_id else Path(str(workspace.source)).stem
            stamp = datetime.now().astimezone()
            folder = builds_dir / f"{stamp:%Y%m%d-%H%M%S}-{label}"
            gateway = None
            sandbox_note = None
            if body.get("sandbox", True):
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

        def _extract(self, body: Any) -> None:
            if not isinstance(body, dict) or not isinstance(body.get("data"), str):
                self._error(HTTPStatus.BAD_REQUEST, "Send {name, data} with data as base64.")
                return
            try:
                data = base64.b64decode(body["data"], validate=True)
            except (binascii.Error, ValueError):
                self._error(HTTPStatus.BAD_REQUEST, "data is not base64.")
                return
            try:
                self._json(extractor(data, str(body.get("name") or "document")))
            except extract.ExtractError as exc:
                self._error(HTTPStatus.BAD_GATEWAY, str(exc))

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
