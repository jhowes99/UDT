"""Local UDT editor.

    python -m dcstudio.server path\\to\\udts.json

Binds to 127.0.0.1. The source export is never overwritten. Edits are saved to
work\\<source name>.edited.json unless --save names another file.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import socket
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from dcstudio import extract
from dcstudio.equipment import load_library
from dcstudio.workspace import EditError, Workspace


ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
LIBRARY = ROOT / "library" / "equipment"
MAX_BODY = 1_000_000
MAX_UPLOAD = 40_000_000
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


class EditorServer(ThreadingHTTPServer):
    # Windows lets a second SO_REUSEADDR socket share a listening port, so two
    # editors could answer on the same address. Claim the port exclusively.
    allow_reuse_address = False

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def make_handler(
    workspace: Workspace,
    sources: list[tuple[str, Path, str]] = UDT_SOURCES,
    imports_dir: Path = ROOT / "work" / "imports",
    extractor: Callable[[bytes, str], dict[str, Any]] = extract.extract,
) -> type[BaseHTTPRequestHandler]:
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        server_version = "dcstudio"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            url = urlparse(self.path)
            if url.path in {"/", "/index.html"}:
                self._file(STATIC / "index.html", "text/html; charset=utf-8")
                return
            with lock:
                try:
                    if url.path == "/api/v1/workspace":
                        self._json(workspace.summary())
                    elif url.path == "/api/v1/udts/detail":
                        type_id = parse_qs(url.query).get("id", [""])[0]
                        self._json(workspace.type_detail(type_id))
                    elif url.path == "/api/v1/udts/export":
                        self._json(workspace.export())
                    elif url.path == "/api/v1/library":
                        self._json({"files": [{k: v for k, v in item.items() if k != "path"} for item in udt_files(sources)]})
                    else:
                        self._error(HTTPStatus.NOT_FOUND, "Not found.")
                except EditError as exc:
                    self._error(HTTPStatus.BAD_REQUEST, str(exc))

        def do_POST(self) -> None:
            url = urlparse(self.path)
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Send application/json.")
                return
            length = int(self.headers.get("Content-Length") or 0)
            limit = MAX_UPLOAD if url.path in {"/api/v1/import", "/api/v1/extract"} else MAX_BODY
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
            with lock:
                try:
                    result = None
                    if url.path == "/api/v1/udts/edit":
                        if not isinstance(body, dict):
                            raise EditError("Edit must be an object.")
                        workspace.apply(body)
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
                    else:
                        self._error(HTTPStatus.NOT_FOUND, "Not found.")
                        return
                    summary = workspace.summary()
                    if result is not None:
                        summary["import"] = result
                    self._json(summary)
                except EditError as exc:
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
) -> tuple[ThreadingHTTPServer, Workspace]:
    save_path = save or (ROOT / "work" / f"{source.stem}.edited.json")
    if save_path.resolve() == source.resolve():
        raise ValueError("The editor does not overwrite the source export. Choose another --save path.")
    workspace = Workspace(source, save_path, load_library(library))
    handler = make_handler(workspace, sources, imports_dir or ROOT / "work" / "imports", extractor)
    server = EditorServer(("127.0.0.1", port), handler)
    return server, workspace


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dcstudio-editor")
    parser.add_argument("source", type=Path)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--port", type=int, default=8420)
    args = parser.parse_args(argv)
    server, workspace = build_server(args.source, args.save, args.port)
    print(f"UDT editor on http://127.0.0.1:{server.server_address[1]}/")
    print(f"Loaded {workspace.loaded_from}. Saves go to {workspace.save_path}. No gateway is contacted.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
