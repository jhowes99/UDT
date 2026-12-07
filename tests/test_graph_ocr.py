import base64
import json
import tempfile
import unittest
import urllib.request
import threading
from pathlib import Path

from dcstudio.graph import GraphError, validate
from dcstudio.graph_ocr import DEMO_TEXT, build_graph, propose
from dcstudio.server import build_server

ROOT = Path(__file__).resolve().parents[1]
UPS = "DataCenter/Electrical/UPS/UPS"
PDU = "DataCenter/Electrical/PDU/PDU"


def page(text, number=1):
    return [{"page": number, "text": text, "method": "text"}]


class ProposeTests(unittest.TestCase):
    def test_links_need_explicit_wording(self):
        found = propose(page("UPS-1A feeds PDU-1A\nPDU-2B fed from UPS-1B\nCRAH-01 and CRAH-02 cool Hall 1\nPM-1 monitors UPS-1A"), {UPS, PDU})
        links = {(item["source"], item["target"]) for item in found["relationships"]}
        self.assertIn(("UPS-1A", "PDU-1A"), links)
        self.assertIn(("UPS-1B", "PDU-2B"), links)
        self.assertNotIn(("CRAH-01", "CRAH-02"), links)
        self.assertFalse(any("PM-1" in pair for pair in links))
        self.assertEqual({node["id"] for node in found["nodes"]}, {"UPS-1A", "PDU-1A", "PDU-2B", "UPS-1B", "CRAH-01", "CRAH-02", "PM-1"})

    def test_udt_is_only_suggested_and_only_when_open(self):
        found = propose(page("UPS-1A feeds PDU-1A"), {UPS})
        by_id = {node["id"]: node for node in found["nodes"]}
        self.assertEqual(by_id["UPS-1A"]["suggestedUdt"], UPS)
        self.assertTrue(by_id["UPS-1A"]["udtInferred"])
        self.assertIsNone(by_id["PDU-1A"]["suggestedUdt"])

    def test_site_links_are_marked_as_assumed(self):
        found = propose(page("Site: North Hall\nUPS-1A feeds PDU-1A"), set())
        self.assertEqual(found["site"]["name"], "North Hall")
        self.assertTrue(all(link["inferred"] for link in found["siteLinks"]))
        self.assertFalse(any(link["inferred"] for link in found["relationships"]))

    def test_ordinary_text_is_not_equipment(self):
        found = propose(page("Meeting at 2 PM 12 in the UPS room. Call ext 1234."), set())
        self.assertEqual(found["nodes"], [])

    def test_demo_is_labeled_and_makes_a_valid_graph(self):
        found = propose(page(DEMO_TEXT), {UPS, PDU})
        self.assertIn("synthetic", DEMO_TEXT)
        self.assertGreaterEqual(len(found["relationships"]), 6)
        nodes = [{**node, "udtType": node["suggestedUdt"] or ""} for node in found["nodes"]]
        nodes.insert(0, {"id": "site", "type": "site", "name": found["site"]["name"], "page": 1, "line": found["site"]["line"]})
        built = build_graph("demo", {"nodes": nodes, "relationships": found["relationships"] + found["siteLinks"]}, "demo")
        graph = built["graph"]
        self.assertEqual(graph["role"], "candidate")
        self.assertEqual(graph["provenance"]["source"], "ocr")
        self.assertFalse(any(item["status"] == "failed" for item in validate(graph, {UPS, PDU})))

    def test_layout_puts_a_source_above_what_it_feeds(self):
        found = propose(page("GEN-1 -> ATS-1\nATS-1 feeds UPS-1A\nPM-1 monitors UPS-1A"), set())
        graph = build_graph("tiers", {"nodes": found["nodes"], "relationships": found["relationships"]}, "doc")["graph"]
        y = {node["id"]: node["y"] for node in graph["nodes"]}
        self.assertLess(y["GEN-1"], y["ATS-1"])
        self.assertLess(y["ATS-1"], y["UPS-1A"])
        self.assertGreater(y["PM-1"], y["UPS-1A"])

    def test_build_skips_links_whose_end_was_dropped(self):
        found = propose(page("UPS-1A feeds PDU-1A"), set())
        kept = [node for node in found["nodes"] if node["id"] == "UPS-1A"]
        built = build_graph("one", {"nodes": kept, "relationships": found["relationships"]}, "doc")
        self.assertEqual(built["graph"]["relationships"], [])
        self.assertEqual(len(built["skipped"]), 1)
        with self.assertRaises(GraphError):
            build_graph("none", {"nodes": [], "relationships": []}, "doc")


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        work = Path(self.tmp.name)
        reader = lambda data, name: {"sha256": "abc", "pages": page(data.decode("utf-8"))}
        self.server, _ = build_server(ROOT / "library" / "udts" / "datacenter-electrical.json", work / "edited.json", 0, extractor=reader, builds_dir=work / "builds")
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def post(self, path, body):
        request = urllib.request.Request(self.base + path, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read())

    def test_pdf_to_reviewed_graph(self):
        proposal = self.post("/api/v1/graphs/ocr", {"name": "one-line.pdf", "data": base64.b64encode(b"UPS-1A feeds PDU-1A").decode("ascii")})
        self.assertEqual(proposal["sha256"], "abc")
        node = next(item for item in proposal["nodes"] if item["id"] == "UPS-1A")
        self.assertEqual(node["suggestedUdt"], UPS)
        picked = {"nodes": [{**item, "udtType": ""} for item in proposal["nodes"]], "relationships": proposal["relationships"]}
        made = self.post("/api/v1/graphs/from-ocr", {"id": "one-line", "source": "one-line.pdf", "sha256": "abc", "picked": picked})
        self.assertEqual(made["graph"]["provenance"]["document"], "one-line.pdf")
        self.assertNotIn("udtType", made["graph"]["nodes"][0]["properties"])
        self.assertEqual(len(made["graph"]["relationships"]), 1)
        demo = self.post("/api/v1/graphs/ocr-demo", {})
        self.assertTrue(demo["synthetic"])
        self.assertIn("synthetic", demo["source"])
