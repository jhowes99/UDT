import base64
import io
import json
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from pathlib import Path

from dcstudio.backup import BackupError, read_backup_types
from dcstudio.build import VERIFY_FOLDER, _prefixed, verify_and_build
from dcstudio.gateway import GatewayError, SandboxGateway
from dcstudio.ignition import index_types, parse_document
from dcstudio.server import build_server

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "ups-synthetic" / "udts.json"
ENVIRONMENT = ROOT / "library" / "udts" / "datacenter-environment.json"
PREFIX = "config/resources/core/ignition/tag-type-definition/"


def backup_bytes() -> bytes:
    """A backup laid out like an 8.3 .gwbk, without the gateway's own files."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(PREFIX + "default/udts.json", "[]")
        archive.writestr(PREFIX + "default/Base/udts.json", json.dumps([{"name": "Motor", "typeId": "", "tags": [{"name": "Running", "tagType": "AtomicTag", "valueSource": "memory", "dataType": "Boolean", "readOnly": True}]}]))
        archive.writestr(PREFIX + "default/Base/unary-resource.json", "{}")
        archive.writestr(PREFIX + "default/Pumps/udts.json", json.dumps([{"name": "Pump", "typeId": "Base/Motor", "tags": []}]))
        archive.writestr(PREFIX + "System/unary-resource.json", "{}")
        archive.writestr("gateway.xml", "<not read/>")
    return buffer.getvalue()


class FakeGateway:
    """Stores what was imported and exports it back, optionally changed."""

    def __init__(self, change=None):
        self.stored = None
        self.change = change

    def status(self):
        return "RUNNING"

    def providers(self):
        return ["System", "default"]

    def import_tags(self, provider, data, policy):
        self.policy = policy
        self.stored = json.loads(data)
        return {"successCount": 3, "failureCount": 0, "failures": []}

    def export_tags(self, provider):
        stored = json.loads(json.dumps(self.stored))
        verify = stored["tags"][0]
        for node in verify["tags"]:
            if self.change:
                self.change(node)
        return {"name": "", "tagType": "Provider", "tags": [stored]}


class BackupTests(unittest.TestCase):
    def test_reads_only_udt_definitions_by_provider(self):
        providers = read_backup_types(backup_bytes())
        self.assertEqual(list(providers), ["default"])
        types = index_types(parse_document(providers["default"]))
        self.assertEqual(set(types), {"Base/Motor", "Pumps/Pump"})
        self.assertEqual(types["Pumps/Pump"].type_id, "Base/Motor")

    def test_rejects_files_that_are_not_backups(self):
        with self.assertRaises(BackupError):
            read_backup_types(b"not a zip")


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.document = json.loads(ENVIRONMENT.read_text(encoding="utf-8"))

    def tearDown(self):
        self.temp.cleanup()

    def test_without_a_sandbox_it_is_not_ready_for_test(self):
        report = verify_and_build(self.document, [], Path(self.temp.name) / "b", "t")
        status = {c["id"]: c["status"] for c in report["checks"]}
        self.assertEqual(status["structure"], "pass")
        self.assertEqual(status["rules"], "pass")
        self.assertEqual(status["addresses"], "warn")
        self.assertEqual(status["sandbox"], "skipped")
        self.assertTrue(report["studioChecksPassed"])
        self.assertFalse(report["readyForTest"])
        self.assertFalse(report["productionReady"])
        self.assertTrue((Path(self.temp.name) / "b" / "udts.json").exists())
        self.assertTrue((Path(self.temp.name) / "b" / "verification.json").exists())

    def test_sandbox_round_trip_passes_when_ignition_keeps_everything(self):
        gateway = FakeGateway()
        report = verify_and_build(self.document, [], Path(self.temp.name) / "b", "t", gateway)
        self.assertEqual(gateway.policy, "Overwrite")
        self.assertEqual(gateway.stored["tags"][0]["name"], VERIFY_FOLDER)
        self.assertTrue(report["readyForTest"])
        self.assertFalse(report["productionReady"])

    def test_sandbox_round_trip_fails_on_a_changed_property(self):
        def change(node):
            if node.get("tagType") == "UdtType" and node["name"] == "TempHumidity":
                node["tags"][0]["dataType"] = "Int4"
            for child in node.get("tags", []):
                change(child)
        report = verify_and_build(self.document, [], Path(self.temp.name) / "b", "t", FakeGateway(change))
        self.assertEqual(report["checks"][-1]["status"], "fail")
        self.assertFalse(report["readyForTest"])

    def test_broken_structure_writes_no_udt_file(self):
        broken = {"name": "_types_", "tagType": "Folder", "tags": [{"name": "Child", "tagType": "UdtType", "typeId": "Missing/Parent", "tags": []}]}
        report = verify_and_build(broken, [], Path(self.temp.name) / "b", "t")
        self.assertEqual(report["checks"][0]["status"], "fail")
        self.assertIsNone(report["udtFile"])
        self.assertFalse((Path(self.temp.name) / "b" / "udts.json").exists())

    def test_prefix_rewrites_every_type_reference(self):
        prefixed = _prefixed(self.document)
        types = index_types(parse_document(prefixed))
        self.assertTrue(all(t.startswith(VERIFY_FOLDER + "/") for t in types))
        self.assertTrue(all(node.type_id == "" or node.type_id.startswith(VERIFY_FOLDER + "/") for node in types.values()))

    def test_gateway_client_still_refuses_remote_hosts(self):
        with self.assertRaises(GatewayError):
            SandboxGateway("http://10.0.0.5:8088", "token")


class GatewayRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.gateway = FakeGateway()
        self.gateway.stored = {"name": "_types_", "tagType": "Folder", "tags": [{"name": VERIFY_FOLDER, "tagType": "Folder", "tags": json.loads(ENVIRONMENT.read_text(encoding="utf-8"))["tags"]}]}
        temp = Path(self.temp.name)
        self.server, self.workspace = build_server(EXAMPLE, temp / "edited.json", 0, sources=[], imports_dir=temp / "imports", gateway_for=lambda url: self.gateway, builds_dir=temp / "builds")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def post(self, path, body):
        request = urllib.request.Request(self.base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(request))

    def test_backup_import_keeps_types_but_not_the_backup(self):
        summary = self.post("/api/v1/import-backup", {"name": "site.gwbk", "mode": "merge", "data": base64.b64encode(backup_bytes()).decode()})
        self.assertEqual(sorted(summary["import"]["added"]), ["Base/Motor", "Pumps/Pump"])
        kept = sorted(p.name for p in (Path(self.temp.name) / "imports").iterdir())
        self.assertEqual(kept, ["site.default.udts.json"])

    def test_providers_hide_system(self):
        data = json.load(urllib.request.urlopen(self.base + "/api/v1/gateway/providers"))
        self.assertEqual(data["providers"], ["default"])

    def test_build_route_writes_a_downloadable_build(self):
        report = self.post("/api/v1/build", {"typeId": "UPS/UPS_Standard"})
        self.assertEqual(report["typeCount"], 1)
        udts = json.load(urllib.request.urlopen(f"{self.base}/api/v1/build/file?build={report['build']}&name={report['udtFile']}"))
        self.assertEqual(index_types(parse_document(udts)).keys(), {"UPS/UPS_Standard"})
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(f"{self.base}/api/v1/build/file?build=..&name=edited.json")


if __name__ == "__main__":
    unittest.main()
