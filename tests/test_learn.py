"""The Learn page's live examples. No gateway needed."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from dcstudio.gateway import GatewayError
from dcstudio.ignition import export_node, load_document
from dcstudio.learn import standard_preview
from dcstudio.server import STANDARDS, build_server
from dcstudio.standards import StandardsError, load_standards

ROOT = Path(__file__).resolve().parents[1]
UDTS = ROOT / "library" / "udts" / "datacenter-all.json"
UPS = "DataCenter/Electrical/UPS/UPS"


class PreviewTest(unittest.TestCase):
    def setUp(self):
        self.root = load_document(UDTS)
        self.standards = load_standards(STANDARDS)

    def test_shows_what_the_standard_would_write_without_changing_the_library(self):
        before = json.dumps(export_node(self.root), sort_keys=True)
        preview = standard_preview(self.root, UPS, self.standards)
        self.assertEqual(json.dumps(export_node(self.root), sort_keys=True), before, "the preview works on a copy")
        self.assertIn("Output/LoadPercent: Load high", preview["result"]["alarms"])
        self.assertEqual(preview["parameters"]["AlmLoadHighPct"], {"dataType": "String", "value": "80"})
        load = next(m for m in preview["members"] if m["path"] == "Output/LoadPercent")
        self.assertEqual(load["native"]["alarms"][0]["setpointA"], {"bindType": "Expression", "value": "{AlmLoadHighPct}"})
        self.assertTrue(preview["members"][0]["native"].get("alarms"), "alarmed members come first")
        self.assertNotIn("tags", load["native"])
        self.assertEqual(preview["memberCount"], preview["result"]["historyTurnedOn"])

    def test_no_standard_is_refused(self):
        with self.assertRaises(StandardsError):
            standard_preview(self.root, "DataCenter/Electrical/UPS/UPS_Modbus", self.standards)
        with self.assertRaises(StandardsError):
            standard_preview(self.root, UPS, None)


def no_sandbox(url):
    raise GatewayError("No sandbox in the unit tests.")


class RouteTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        folder = Path(self.dir.name)
        self.server, self.ws = build_server(UDTS, folder / "out.json", 0, gateway_for=no_sandbox, builds_dir=folder / "builds")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.dir.cleanup()

    def test_page_and_preview_route(self):
        with urllib.request.urlopen(self.base + "/learn.html") as response:
            self.assertIn(b"Learn", response.read())
        with urllib.request.urlopen(self.base + "/api/v1/learn/standard?id=" + urllib.request.quote(UPS, safe="")) as response:
            preview = json.loads(response.read())
        self.assertEqual(preview["type"], UPS)
        self.assertFalse(self.ws.dirty, "a preview must not edit the workspace")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(self.base + "/api/v1/learn/standard?id=No/Such")
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()


if __name__ == "__main__":
    unittest.main()
