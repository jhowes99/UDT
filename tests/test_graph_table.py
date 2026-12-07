import base64
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from dcstudio.bulk import BulkError
from dcstudio.graph import validate
from dcstudio.graph_ocr import build_graph
from dcstudio.graph_table import columns, guess_mapping, propose, read_rows
from dcstudio.server import build_server

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "central-export-sample" / "equipment.csv"


class TableTests(unittest.TestCase):
    def setUp(self):
        self.rows = read_rows(SAMPLE.read_bytes(), SAMPLE.name)
        self.mapping = guess_mapping(columns(self.rows))

    def test_guess_prefills_the_obvious_columns(self):
        self.assertEqual(self.mapping["id"], "Tag")
        self.assertEqual(self.mapping["feedsFrom"], "Fed From")
        self.assertEqual(self.mapping["category"], "System")
        self.assertEqual(self.mapping["udtType"], "UDT")

    def test_links_come_from_the_named_column_and_missing_tags_stay_unresolved(self):
        found = propose(self.rows, self.mapping, {"DataCenter/Electrical/UPS/UPS_Modbus"}, SAMPLE.name)
        links = {(item["source"], item["target"]) for item in found["relationships"]}
        self.assertIn(("UTIL-1", "ATS-1"), links)
        self.assertIn(("GEN-1", "ATS-1"), links)
        self.assertIn(("PDU-1A", "CRAH-01"), links)
        self.assertNotIn("PDU-9Z", {node["id"] for node in found["nodes"]})
        self.assertEqual(found["unresolved"][0]["missing"], "PDU-9Z")
        without = propose(self.rows, {"id": "Tag"}, set(), SAMPLE.name)
        self.assertEqual(without["relationships"], [])

    def test_udt_from_the_export_is_used_only_when_that_udt_is_open(self):
        found = propose(self.rows, self.mapping, {"DataCenter/Electrical/UPS/UPS_Modbus"}, SAMPLE.name)
        by_id = {node["id"]: node for node in found["nodes"]}
        self.assertEqual(by_id["UPS-1A"]["suggestedUdt"], "DataCenter/Electrical/UPS/UPS_Modbus")
        self.assertFalse(by_id["UPS-1A"]["udtInferred"])
        self.assertIsNone(by_id["CRAH-01"]["suggestedUdt"])
        self.assertEqual(by_id["CRAH-01"]["udtMissing"], "DataCenter/Mechanical/Cooling/CRAH_BACnet")
        self.assertEqual(by_id["CHLR-1"]["category"], "Cooling")

    def test_reviewed_export_builds_a_valid_graph(self):
        found = propose(self.rows, self.mapping, None, SAMPLE.name)
        nodes = [{**node, "udtType": node["suggestedUdt"] or ""} for node in found["nodes"]]
        nodes.insert(0, {"id": "site", "type": "site", "name": found["site"]["name"]})
        built = build_graph("export", {"nodes": nodes, "relationships": found["relationships"] + found["siteLinks"], "kind": "table"}, SAMPLE.name)
        graph = built["graph"]
        self.assertEqual(graph["provenance"]["source"], "table")
        chiller = next(node for node in graph["nodes"] if node["id"] == "CHLR-1")
        self.assertEqual(chiller["properties"]["category"], "Cooling")
        self.assertFalse(any(item["status"] == "failed" and item["id"].startswith(("graph:relationship", "graph:missing-endpoint")) for item in validate(graph)))

    def test_json_exports_and_bad_input(self):
        rows = read_rows(json.dumps({"items": [{"tag": "UPS-1", "upstream": ["SWGR-1"]}, {"tag": "SWGR-1"}]}).encode(), "export.json")
        found = propose(rows, guess_mapping(columns(rows)))
        self.assertEqual(found["relationships"][0]["source"], "SWGR-1")
        with self.assertRaises(BulkError):
            read_rows(b"{not json", "bad.json")
        with self.assertRaises(BulkError):
            propose(rows, {})


class TableRouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        work = Path(self.tmp.name)
        self.server, _ = build_server(ROOT / "library" / "udts" / "datacenter-all.json", work / "edited.json", 0, builds_dir=work / "builds")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def post(self, path, body):
        request = urllib.request.Request(self.base + path, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read())

    def test_columns_then_proposal(self):
        data = base64.b64encode(SAMPLE.read_bytes()).decode("ascii")
        info = self.post("/api/v1/graphs/table-columns", {"name": SAMPLE.name, "data": data})
        self.assertEqual(info["rows"], 13)
        self.assertEqual(info["mapping"]["id"], "Tag")
        proposal = self.post("/api/v1/graphs/table", {"name": SAMPLE.name, "data": data, "mapping": info["mapping"]})
        self.assertEqual(proposal["kind"], "table")
        self.assertTrue(proposal["sha256"])
        ups = next(node for node in proposal["nodes"] if node["id"] == "UPS-1A")
        self.assertEqual(ups["suggestedUdt"], "DataCenter/Electrical/UPS/UPS_Modbus")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post("/api/v1/graphs/table", {"name": SAMPLE.name, "data": data, "mapping": {}})
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()
