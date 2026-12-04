import base64
import json
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from dcstudio import extract
from dcstudio.ignition import index_types, load_document, members_of, needed_types
from dcstudio.server import build_server, start_autosave
from dcstudio.validation import validate_types
from dcstudio.workspace import EditError, Workspace

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "ups-synthetic" / "udts.json"
LIBRARY = ROOT / "library" / "udts"
GATEWAY_EXPORT = ROOT / "tests" / "fixtures" / "sandbox-export-ups-synthetic.json"


class LibraryTests(unittest.TestCase):
    def test_every_library_file_validates_clean(self):
        for path in sorted(LIBRARY.glob("*.json")):
            root = load_document(path)
            types = index_types(root)
            self.assertTrue(types, path.name)
            self.assertEqual(validate_types(root, types, "standard"), [], path.name)

    def test_library_matches_generator(self):
        from tools import build_udt_library as builder

        on_disk = json.loads((LIBRARY / "datacenter-all.json").read_text(encoding="utf-8"))
        self.assertEqual(on_disk, json.loads(json.dumps(builder.document(""))))

    def test_protocol_children_leave_addresses_to_parameters(self):
        types = index_types(load_document(LIBRARY / "datacenter-all.json"))
        modbus = types["DataCenter/Electrical/UPS/UPS_Modbus"]
        paths = {m.opc_item_path for m in members_of(modbus) if m.value_source == "opc"}
        self.assertTrue(paths)
        self.assertTrue(all(p.startswith("ns=1;s=[{DeviceName}]{Addr_") for p in paths))
        self.assertTrue(all(spec.get("value") in ("", "Ignition OPC UA Server") for spec in modbus.props["parameters"].values()))

    def test_rfc1628_child_uses_the_ups_mib_base(self):
        types = index_types(load_document(LIBRARY / "datacenter-all.json"))
        rfc = types["DataCenter/Electrical/UPS/UPS_SNMP_RFC1628"]
        paths = [m.opc_item_path for m in members_of(rfc) if m.value_source == "opc"]
        self.assertTrue(all("]1.3.6.1.2.1.33.1." in p for p in paths))
        battery = next(m for m in members_of(rfc) if m.path == "Battery/ChargePercent")
        self.assertTrue(battery.opc_item_path.endswith("1.3.6.1.2.1.33.1.2.4.0"))

    def test_library_is_named_for_a_person(self):
        from dcstudio.equipment import load_library
        from dcstudio.faceplate import load_faceplates
        from dcstudio.ignition import effective_node

        definitions = load_library(ROOT / "library" / "equipment" / "datacenter")
        plates = load_faceplates(ROOT / "library" / "faceplates")
        self.assertEqual(len(definitions), 18)
        types = index_types(load_document(LIBRARY / "datacenter-all.json"))
        for definition in definitions:
            head = definition.name.split(" (")[0]
            self.assertNotIn(f"({head})", definition.name, definition.id)
            self.assertTrue(definition.description)
            self.assertEqual(definition.approval_status, "draft")
            plate = plates[definition.faceplate_ref]
            self.assertEqual(plate.writes, ())
            self.assertEqual(plate.reads, tuple(point.id for point in definition.points))
            self.assertEqual(plate.path_parameter, "tagPath")
        live = effective_node(types, "DataCenter/Electrical/UPS/UPS_Modbus")
        voltage = next(member for member in members_of(live) if member.path == "Input/VoltageL1")
        self.assertIn("manufacturer", voltage.props["documentation"])


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Workspace(EXAMPLE, Path(self.temp.name) / "edited.json", [])

    def tearDown(self):
        self.temp.cleanup()

    def test_merge_adds_new_types_and_skips_existing(self):
        library = json.loads((LIBRARY / "datacenter-environment.json").read_text(encoding="utf-8"))
        result = self.workspace.import_document(library, "merge", "environment.json")
        self.assertIn("DataCenter/Environment/Sensors/TempHumidity_MQTT", result["added"])
        self.assertIn("UPS/UPS_Standard", self.workspace.types())
        again = self.workspace.import_document(library, "merge", "environment.json")
        self.assertEqual(again["added"], [])
        self.assertEqual(len(again["skipped"]), len(result["added"]))
        self.workspace.undo()
        self.assertNotIn("DataCenter/Common/Device", self.workspace.types())

    def test_replace_swaps_the_list_and_reads_a_gateway_export(self):
        export = json.loads(GATEWAY_EXPORT.read_text(encoding="utf-8"))
        result = self.workspace.import_document(export, "replace", "gateway.json")
        self.assertEqual(result["added"], ["UPS/UPS_Standard"])

    def test_import_without_udts_is_refused(self):
        with self.assertRaises(EditError):
            self.workspace.import_document({"name": "", "tagType": "Folder", "tags": []}, "merge", "empty.json")

    def test_export_type_carries_its_parents(self):
        library = json.loads((LIBRARY / "datacenter-electrical.json").read_text(encoding="utf-8"))
        self.workspace.import_document(library, "replace", "electrical.json")
        exported = self.workspace.export_type("DataCenter/Electrical/UPS/UPS_Modbus")
        types = index_types(load_document_from(exported))
        self.assertEqual(set(types), {"DataCenter/Common/Device", "DataCenter/Electrical/UPS/UPS", "DataCenter/Electrical/UPS/UPS_Modbus"})

    def test_detail_lists_inherited_members_and_parameter_sources(self):
        library = json.loads((LIBRARY / "datacenter-electrical.json").read_text(encoding="utf-8"))
        self.workspace.import_document(library, "replace", "electrical.json")
        detail = self.workspace.type_detail("DataCenter/Electrical/UPS/UPS")
        inherited = {m["path"]: m["from"] for m in detail["inherited"]}
        self.assertEqual(inherited["Info/Manufacturer"], "DataCenter/Common/Device")
        self.assertEqual(detail["parameterSources"]["DeviceName"], "DataCenter/Common/Device")
        overriding = [m for m in self.workspace.type_detail("DataCenter/Electrical/UPS/UPS_Modbus")["members"] if m["overrides"]]
        self.assertTrue(overriding)
        self.assertTrue(all(m["dataType"] for m in overriding))

    def test_child_type_inherits_and_overrides_one_member(self):
        library = json.loads((LIBRARY / "datacenter-electrical.json").read_text(encoding="utf-8"))
        self.workspace.import_document(library, "replace", "electrical.json")
        parent = "DataCenter/Electrical/UPS/UPS_Modbus"
        self.workspace.apply({"op": "addType", "parent": parent, "name": "UPS_Modbus_ModelX", "documentation": "test"})
        child = "DataCenter/Electrical/UPS/UPS_Modbus_ModelX"
        detail = self.workspace.type_detail(child)
        self.assertEqual(detail["parent"], parent)
        self.assertEqual(detail["members"], [])
        with self.assertRaises(EditError):
            self.workspace.apply({"op": "addType", "parent": parent, "name": "UPS_Modbus_ModelX"})
        self.workspace.apply({"op": "overrideMember", "typeId": child, "path": "Info/Model"})
        self.workspace.apply({"op": "setMember", "typeId": child, "path": "Info/Model", "field": "engUnit", "value": "x"})
        detail = self.workspace.type_detail(child)
        self.assertEqual([(m["path"], m["overrides"], m["engUnit"]) for m in detail["members"]], [("Info/Model", parent, "x")])
        self.assertIn(("Info/Firmware", parent), [(m["path"], m["from"]) for m in detail["inherited"]])
        self.workspace.apply({"op": "setParameter", "typeId": child, "key": "DeviceName", "dataType": "String", "value": "ups1"})
        self.assertEqual(self.workspace.type_detail(child)["parameterOverrides"], {"DeviceName": "DataCenter/Common/Device"})
        self.workspace.undo()
        self.workspace.undo()
        self.workspace.undo()
        self.workspace.undo()
        self.assertNotIn(child, self.workspace.types())

    def test_add_member_from_a_document_is_read_only_with_its_source(self):
        self.workspace.apply({
            "op": "addMember", "typeId": "UPS/UPS_Standard", "folder": "Extracted", "name": "Model",
            "dataType": "String", "valueSource": "opc", "readOnly": True,
            "opcItemPath": "[UPS_Device]HRS1024:20", "documentation": "UNVERIFIED. From guide.pdf page 1.",
        })
        member = next(m for m in members_of(self.workspace.types()["UPS/UPS_Standard"]) if m.path == "Extracted/Model")
        self.assertTrue(member.props["readOnly"])
        self.assertEqual(member.opc_item_path, "[UPS_Device]HRS1024:20")

    def test_autosave_writes_only_when_there_are_edits(self):
        lock = threading.Lock()
        stop = start_autosave(self.workspace, lock, 0.05)
        try:
            time.sleep(0.2)
            self.assertFalse(self.workspace.save_path.exists())
            with lock:
                self.workspace.apply({"op": "setParameter", "typeId": "UPS/UPS_Standard", "key": "Site", "value": "DC1"})
            deadline = time.time() + 2
            while self.workspace.dirty and time.time() < deadline:
                time.sleep(0.05)
            self.assertFalse(self.workspace.dirty)
            self.assertTrue(self.workspace.save_path.exists())
            self.assertIsNotNone(self.workspace.saved_at)
        finally:
            stop.set()


def load_document_from(data):
    from dcstudio.ignition import parse_document

    return parse_document(data)


class ExtractTests(unittest.TestCase):
    PAGES = [
        {"page": 1, "method": "text-layer", "text": "Model string   [UPS_Device]HRS1024:20\nBroken HRS10000.0:20 never subscribes"},
        {"page": 2, "method": "ocr", "text": "Output voltage   40123   UINT16   V\nZone temp  AI 3\nupsBatteryVoltage 1.3.6.1.2.1.33.1.2.5.0"},
    ]

    def test_points_keep_what_the_page_says(self):
        points = extract.find_points(self.PAGES)
        by_kind = {p["kind"]: p for p in points}
        self.assertEqual(by_kind["ignition-modbus"]["opcItemPath"], "[UPS_Device]HRS1024:20")
        self.assertEqual(by_kind["ignition-modbus"]["dataType"], "String")
        self.assertEqual(by_kind["modbus-register"]["address"], "40123")
        self.assertIsNone(by_kind["modbus-register"]["opcItemPath"])
        self.assertEqual(by_kind["modbus-register"]["dataType"], "Int4")
        self.assertEqual(by_kind["bacnet-object"]["address"], "AI 3")
        self.assertEqual(by_kind["snmp-oid"]["address"], "1.3.6.1.2.1.33.1.2.5.0")
        self.assertTrue(all(p["verified"] is False for p in points))
        self.assertNotIn("HRS10000", [p["address"] for p in points])

    def test_read_document_runs_docker_with_no_network(self):
        seen = {}

        def runner(command, **kwargs):
            seen["command"] = command
            return subprocess.CompletedProcess(command, 0, json.dumps({"kind": "image", "pages": [{"page": 1, "method": "ocr", "text": "HRF100"}]}).encode(), b"")

        with mock.patch.dict("os.environ", {"DCSTUDIO_OCR_COMMAND": ""}):
            report = extract.extract(b"\x89PNG", "shot.png", runner=runner)
        self.assertIn("--network", seen["command"])
        self.assertEqual(seen["command"][seen["command"].index("--network") + 1], "none")
        self.assertEqual(report["points"][0]["address"], "HRF100")

    def test_missing_image_says_how_to_build_it(self):
        def runner(command, **kwargs):
            return subprocess.CompletedProcess(command, 125, b"", b"Unable to find image 'dcstudio-ocr:latest' locally")

        with self.assertRaisesRegex(extract.ExtractError, "docker build -t dcstudio-ocr ocr"):
            extract.read_document(b"%PDF-1.7", runner=runner)


class ServerRouteTests(unittest.TestCase):
    def test_extract_and_library_routes(self):
        with tempfile.TemporaryDirectory() as temp:
            fake = lambda data, name: {"source": name, "bytes": len(data), "points": []}
            server, _ = build_server(EXAMPLE, Path(temp) / "edited.json", 0, sources=[("Library", LIBRARY, "*.json")], imports_dir=Path(temp) / "imports", extractor=fake)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_address[1]}"
            try:
                body = json.dumps({"name": "a.pdf", "data": base64.b64encode(b"%PDF-x").decode()}).encode()
                request = urllib.request.Request(base + "/api/v1/extract", body, {"Content-Type": "application/json"})
                self.assertEqual(json.load(urllib.request.urlopen(request))["bytes"], 6)
                files = json.load(urllib.request.urlopen(base + "/api/v1/library"))["files"]
                self.assertIn("Library:datacenter-all.json", [f["id"] for f in files])
                self.assertNotIn("path", files[0])
                load = urllib.request.Request(base + "/api/v1/library/load", json.dumps({"id": "Library:datacenter-mechanical.json", "mode": "merge"}).encode(), {"Content-Type": "application/json"})
                summary = json.load(urllib.request.urlopen(load))
                self.assertIn("DataCenter/Mechanical/Liquid/CDU_BACnet", summary["import"]["added"])
                bad = urllib.request.Request(base + "/api/v1/library/load", json.dumps({"id": "Library:../../secrets"}).encode(), {"Content-Type": "application/json"})
                with self.assertRaises(urllib.error.HTTPError):
                    urllib.request.urlopen(bad)
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
