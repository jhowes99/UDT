import http.client
import json
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from dcstudio.equipment import load_library
from dcstudio.ignition import index_types, parse_node
from dcstudio.server import GET_ROUTES, MAX_BODY, POST_ROUTES, build_server
from dcstudio.workspace import EditError, Workspace


ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "equipment"


DOCUMENT = {
    "name": "_types_",
    "tagType": "Folder",
    "tags": [
        {
            "name": "UPS",
            "tagType": "Folder",
            "tags": [
                {
                    "name": "UPS_Base",
                    "tagType": "UdtType",
                    "typeId": "",
                    "parameters": {"opcServer": {"dataType": "String", "value": "Ignition OPC UA Server"}},
                    "tags": [
                        {"name": "InputVoltage", "tagType": "AtomicTag", "dataType": "Float4", "valueSource": "opc"}
                    ],
                },
                {"name": "UPS_Child", "tagType": "UdtType", "typeId": "UPS/UPS_Base", "tags": []},
            ],
        }
    ],
}


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.source = Path(self.dir.name) / "udts.json"
        self.source.write_text(json.dumps(DOCUMENT), encoding="utf-8")
        self.save = Path(self.dir.name) / "work" / "udts.edited.json"
        self.ws = Workspace(self.source, self.save, load_library(LIBRARY))

    def tearDown(self):
        self.dir.cleanup()

    def test_edit_shows_up_in_export(self):
        self.ws.apply({"op": "setMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "field": "opcItemPath", "value": "ns=1;s=InputVoltage"})
        self.ws.apply({"op": "addMember", "typeId": "UPS/UPS_Base", "folder": "Meters", "name": "LoadPercent", "dataType": "Float4", "valueSource": "opc"})
        exported = parse_node(self.ws.export())
        base = index_types(exported)["UPS/UPS_Base"]
        self.assertEqual(base.children[0].props["opcItemPath"], "ns=1;s=InputVoltage")
        folder = next(child for child in base.children if child.name == "Meters")
        self.assertEqual(folder.children[0].name, "LoadPercent")

    def test_bound_source_path_shows_as_text_and_stays_bound(self):
        path = "[{Provider}]Devices/{DeviceName}/Status"
        self.ws.apply({"op": "addMember", "typeId": "UPS/UPS_Base", "name": "Status", "dataType": "Boolean", "valueSource": "reference"})
        self.ws.apply({"op": "setMember", "typeId": "UPS/UPS_Base", "path": "Status", "field": "sourceTagPath", "value": path})
        stored = index_types(parse_node(self.ws.export()))["UPS/UPS_Base"]
        self.assertEqual(next(c for c in stored.children if c.name == "Status").props["sourceTagPath"], {"bindType": "parameter", "binding": path})
        own = next(m for m in self.ws.type_detail("UPS/UPS_Base")["members"] if m["path"] == "Status")
        inherited = next(m for m in self.ws.type_detail("UPS/UPS_Child")["inherited"] if m["path"] == "Status")
        self.assertEqual((own["sourceTagPath"], inherited["sourceTagPath"]), (path, path))
        # Sending the shown text back keeps the binding, not a printed dict.
        self.ws.apply({"op": "setMember", "typeId": "UPS/UPS_Base", "path": "Status", "field": "sourceTagPath", "value": own["sourceTagPath"]})
        stored = index_types(parse_node(self.ws.export()))["UPS/UPS_Base"]
        self.assertEqual(next(c for c in stored.children if c.name == "Status").props["sourceTagPath"], {"bindType": "parameter", "binding": path})

    def test_editor_match_matches_cli_match(self):
        detail = self.ws.type_detail("UPS/UPS_Base")
        self.assertEqual(detail["match"]["classification"], "insufficient_information")
        self.ws.apply({"op": "addMember", "typeId": "UPS/UPS_Base", "name": "LoadPercent", "dataType": "Float4", "valueSource": "opc"})
        self.ws.apply({"op": "setParameter", "typeId": "UPS/UPS_Base", "key": "opcDevice", "dataType": "String"})
        detail = self.ws.type_detail("UPS/UPS_Base")
        self.assertEqual(detail["match"]["classification"], "compatible_through_manufacturer_mapping")
        self.assertFalse(detail["match"]["productionExportAllowed"])

    def test_cycle_is_rejected_and_rolled_back(self):
        with self.assertRaises(EditError):
            self.ws.apply({"op": "setParent", "typeId": "UPS/UPS_Base", "parent": "UPS/UPS_Child"})
        self.assertEqual(self.ws.types()["UPS/UPS_Base"].type_id, "")
        self.assertFalse(self.ws.history)

    def test_bad_data_type_is_rejected(self):
        with self.assertRaises(EditError):
            self.ws.apply({"op": "setMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "field": "dataType", "value": "Float"})
        with self.assertRaises(EditError):
            self.ws.apply({"op": "setMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "field": "alarms", "value": "x"})

    def test_undo_and_redo(self):
        self.ws.apply({"op": "renameMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "name": "VoltageIn"})
        self.ws.undo()
        self.assertEqual(self.ws.types()["UPS/UPS_Base"].children[0].name, "InputVoltage")
        self.ws.redo()
        self.assertEqual(self.ws.types()["UPS/UPS_Base"].children[0].name, "VoltageIn")

    def test_validation_issues_follow_members_and_read_only_clears_them(self):
        detail = self.ws.type_detail("UPS/UPS_Base")
        self.assertEqual(
            [(i["code"], i["where"]) for i in detail["issues"]],
            [("opc-path-missing", "UPS/UPS_Base/InputVoltage"), ("write-open", "UPS/UPS_Base/InputVoltage")],
        )
        self.assertEqual(self.ws.type_detail("UPS/UPS_Child")["issues"], [])
        counts = {t["id"]: t["issues"]["error"] for t in self.ws.summary()["types"]}
        self.assertEqual(counts, {"UPS/UPS_Base": 1, "UPS/UPS_Child": 0})

        self.ws.apply({"op": "setMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "field": "readOnly", "value": True})
        self.assertEqual([i["code"] for i in self.ws.type_detail("UPS/UPS_Base")["issues"]], ["opc-path-missing"])
        self.assertTrue(self.ws.type_detail("UPS/UPS_Base")["members"][0]["readOnly"])

        self.ws.apply({"op": "setMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "field": "readOnly", "value": False})
        self.assertNotIn("readOnly", self.ws.export()["tags"][0]["tags"][0]["tags"][0])
        with self.assertRaises(EditError):
            self.ws.apply({"op": "setMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "field": "readOnly", "value": "yes"})

    def test_save_writes_working_copy_not_source(self):
        before = self.source.read_text(encoding="utf-8")
        self.ws.apply({"op": "removeMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage"})
        self.ws.save()
        self.assertEqual(self.source.read_text(encoding="utf-8"), before)
        saved = json.loads(self.save.read_text(encoding="utf-8"))
        reopened = Workspace(self.source, self.save, [])
        self.assertEqual(reopened.loaded_from, self.save)
        self.assertEqual(index_types(parse_node(saved))["UPS/UPS_Base"].children, [])


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        source = Path(self.dir.name) / "udts.json"
        source.write_text(json.dumps(DOCUMENT), encoding="utf-8")
        self.server, self.ws = build_server(source, Path(self.dir.name) / "out.json", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.dir.cleanup()

    def request(self, path, body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": "application/json"} if body is not None else {})
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read())

    def test_page_and_round_trip(self):
        with urllib.request.urlopen(self.base + "/") as response:
            self.assertIn(b"UDT Studio", response.read())
        summary = self.request("/api/v1/workspace")
        self.assertEqual([t["id"] for t in summary["types"]], ["UPS/UPS_Base", "UPS/UPS_Child"])
        self.assertFalse(summary["gatewayVerified"])
        self.request("/api/v1/udts/edit", {"op": "setMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "field": "engUnit", "value": "V"})
        detail = self.request("/api/v1/udts/detail?id=UPS%2FUPS_Base")
        self.assertEqual(detail["members"][0]["engUnit"], "V")
        self.assertEqual(detail["native"]["tags"][0]["engUnit"], "V")

    def test_bad_edit_returns_400(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/v1/udts/edit", {"op": "setParent", "typeId": "UPS/UPS_Base", "parent": "UPS/UPS_Child"})
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()

    def test_every_route_has_a_handler(self):
        handler = self.server.RequestHandlerClass
        for method, routes in (("get", GET_ROUTES), ("post", POST_ROUTES)):
            for path, route in routes.items():
                self.assertTrue(path.startswith("/api/v1/"), path)
                self.assertTrue(callable(getattr(handler, route.handler, None)), f"{path} -> {route.handler}")
                if method == "get":
                    # The test bench status waits on the gateway and reads no workspace, so it alone runs unlocked.
                    self.assertTrue((route.locked or path == "/api/v1/testbench/status") and route.handler.startswith("get_"), path)

    def test_routes_answer_with_their_status_and_message(self):
        port = self.server.server_address[1]

        def send(method, path, body=None, length=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            data = None if body is None else json.dumps(body).encode("utf-8")
            conn.putrequest(method, path)
            if method == "POST":
                conn.putheader("Content-Type", "application/json")
                conn.putheader("Content-Length", str(length if length is not None else len(data or b"")))
            conn.endheaders()
            if data and length is None:
                conn.send(data)
            response = conn.getresponse()
            payload = json.loads(response.read() or b"null")
            conn.close()
            return response.status, payload

        for path in ("/api/v1/workspace", "/api/v1/udts/detail?id=UPS%2FUPS_Base", "/api/v1/udts/export", "/api/v1/library",
                     "/api/v1/equipment", "/api/v1/diff", "/api/v1/oem/sources", "/api/v1/engineering/search?q=ups",
                     "/api/v1/instances/template?id=UPS%2FUPS_Base"):
            self.assertEqual(send("GET", path)[0], 200, path)
        self.assertEqual(send("GET", "/api/v1/evidence/export?build=missing"), (404, {"error": "No evidence for that build."}))
        self.assertEqual(send("GET", "/api/v1/build/file?build=x&name=..%2Fsecret.json"), (404, {"error": "No such build file."}))
        self.assertEqual(send("GET", "/api/v1/instances/template?id=Nope")[0], 400)
        self.assertEqual(send("GET", "/api/v1/nothing"), (404, {"error": "Not found."}))

        status, summary = send("POST", "/api/v1/udts/edit", {"op": "setMember", "typeId": "UPS/UPS_Base", "path": "InputVoltage", "field": "engUnit", "value": "A"})
        self.assertEqual(status, 200)
        self.assertTrue(summary["canUndo"])
        self.assertTrue(send("POST", "/api/v1/undo", {})[1]["canRedo"])
        self.assertEqual(send("POST", "/api/v1/udts/edit", ["not", "an", "object"]), (400, {"error": "Edit must be an object."}))
        self.assertEqual(send("POST", "/api/v1/engineering/snapshot", {"role": "other"}), (400, {"error": "Role must be baseline or candidate."}))
        self.assertEqual(send("POST", "/api/v1/extract", {"data": "%%%"}), (400, {"error": "data is not base64."}))
        self.assertEqual(send("POST", "/api/v1/graphs/ocr-demo", {})[0], 200)
        self.assertEqual(send("POST", "/api/v1/graphs/nothing", {}), (404, {"error": "No such graph action."}))
        self.assertEqual(send("POST", "/api/v1/nothing", {}), (404, {"error": "Not found."}))
        self.assertEqual(send("POST", "/api/v1/udts/edit", length=MAX_BODY + 1)[0], 413)
        for upload in ("/api/v1/import", "/api/v1/import-backup", "/api/v1/extract", "/api/v1/graphs/ocr"):
            self.assertGreater(POST_ROUTES[upload].limit, MAX_BODY, upload)

    def test_pages_and_their_assets_are_served(self):
        port = self.server.server_address[1]

        def get(path):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET", path)
            response = conn.getresponse()
            body = response.read()
            conn.close()
            return response.status, response.getheader("Content-Type") or "", body

        for page in ("/", "/graph.html"):
            status, _, body = get(page)
            self.assertEqual(status, 200, page)
            assets = re.findall(r'(?:src|href)="(/(?:css|js)/[^"]+)"', body.decode("utf-8"))
            self.assertTrue(assets, page)
            for asset in assets:
                status, kind, _ = get(asset)
                self.assertEqual(status, 200, asset)
                self.assertIn("text/css" if asset.endswith(".css") else "text/javascript", kind, asset)
        for path in ("/js/../server.py", "/js/%2e%2e/server.py", "/js/studio.css", "/css/theme.js", "/js/Studio.js", "/js/missing.js", "/static/js/studio.js"):
            self.assertNotEqual(get(path)[0], 200, path)

    def test_foreign_host_header_is_refused(self):
        port = self.server.server_address[1]
        for host in ("evil.example", f"evil.example:{port}", "127.0.0.1.evil.example", "", None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.putrequest("GET", "/api/v1/workspace", skip_host=True)
            if host is not None:
                conn.putheader("Host", host)
            conn.endheaders()
            response = conn.getresponse()
            response.read()
            conn.close()
            self.assertEqual(response.status, 403, host)

    def test_loopback_host_headers_are_allowed(self):
        port = self.server.server_address[1]
        for host in (f"127.0.0.1:{port}", f"localhost:{port}", "localhost", f"[::1]:{port}", "LOCALHOST:8420"):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.putrequest("GET", "/api/v1/workspace", skip_host=True)
            conn.putheader("Host", host)
            conn.endheaders()
            response = conn.getresponse()
            response.read()
            conn.close()
            self.assertEqual(response.status, 200, host)

    def test_refuses_to_overwrite_source(self):
        source = Path(self.dir.name) / "udts.json"
        with self.assertRaises(ValueError):
            build_server(source, source, 0)

    def test_second_editor_cannot_share_the_port(self):
        source = Path(self.dir.name) / "udts.json"
        with self.assertRaises(OSError):
            build_server(source, Path(self.dir.name) / "other.json", self.server.server_address[1])


if __name__ == "__main__":
    unittest.main()
