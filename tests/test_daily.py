"""The daily status: summaries only, read-only gateway calls, and a part that fails does not stop the rest."""

import io
import json
import tempfile
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from dcstudio import cli, daily
from dcstudio.gateway import GatewayError
from dcstudio.ignition import parse_document

LIBRARY = parse_document({"name": "", "tagType": "Folder", "tags": [{"name": "_types_", "tagType": "Folder", "tags": [
    {"name": "UPS", "tagType": "Folder", "tags": [
        {"name": "UPS_Base", "tagType": "UdtType", "tags": [{"name": "Load", "tagType": "AtomicTag", "valueSource": "memory", "dataType": "Float4", "engUnit": "%"}]},
    ]},
]}]})

# Names that must never reach the status: an instance, a device, a connection, a project, an address.
SECRET_NAMES = ["ACME-Site-7", "ACME-UPS-01", "acme-plc-north", "ACME Client Project", "10.20.30.40", "s3cret"]


def export() -> dict:
    return {"tags": [
        {"name": "_types_", "tagType": "Folder", "tags": [
            {"name": "UPS", "tagType": "Folder", "tags": [
                {"name": "UPS_Base", "tagType": "UdtType", "tags": [{"name": "Load", "tagType": "AtomicTag", "valueSource": "memory", "dataType": "Float4", "engUnit": "kW"}]},
                {"name": "UPS_Local", "tagType": "UdtType", "tags": []},
            ]},
            {"name": "_StudioVerify", "tagType": "Folder", "tags": [{"name": "Probe", "tagType": "UdtType", "tags": []}]},
        ]},
        {"name": "ACME-Site-7", "tagType": "Folder", "tags": [
            {"name": "ACME-UPS-01", "tagType": "UdtInstance", "typeId": "UPS/UPS_Base", "tags": [{"name": "Load", "value": 41.5}]},
            {"name": "ACME-UPS-02", "tagType": "UdtInstance", "typeId": "UPS/UPS_Base"},
        ]},
        {"name": "_StudioVerify", "tagType": "Folder", "tags": [{"name": "Test", "tagType": "UdtInstance", "typeId": "_StudioVerify/Probe"}]},
    ]}


def project_zip(views: int) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("project.json", json.dumps({"title": "ACME Client Project"}))
        for n in range(views):
            archive.writestr(f"com.inductiveautomation.perspective/views/ACME-Site-7/View{n}/view.json", "{}")
    return buffer.getvalue()


class FakeGateway:
    """Read-only calls only. Any other call fails the test."""

    def __init__(self, broken=()):
        self.broken = set(broken)
        self.calls = []

    def _call(self, name, value):
        self.calls.append(name)
        if name in self.broken:
            raise GatewayError(f"{name} returned HTTP 403.")
        return value

    def status(self):
        return self._call("status", "RUNNING")

    def providers(self):
        return self._call("providers", ["default"])

    def export_tags(self, provider):
        return self._call("export_tags", export())

    def resources(self, resource):
        device = {"name": "acme-plc-north", "enabled": True, "config": {"profile": {"type": "ModbusTcp"}, "settings": {"connectivity": {"hostname": "10.20.30.40", "password": "s3cret"}}},
                  "healthchecks": {"status": {"result": {"healthy": True}}}}
        return self._call("resources", [device, {**device, "enabled": False, "healthchecks": {}}])

    def project_names(self):
        return self._call("project_names", ["ACME Client Project"])

    def export_project(self, name):
        return self._call("export_project", project_zip(3))

    def __getattr__(self, name):
        raise AssertionError(f"The daily status must not call {name}.")


class DailyStatusTests(unittest.TestCase):
    def build(self, gateway, previous=None):
        with tempfile.TemporaryDirectory() as folder:
            return daily.build(root=Path(folder), library=LIBRARY, latest_bench={}, runs=[],
                               gateways=[("dev", "Dev gateway", lambda: gateway)],
                               not_set_up=[{"name": "qa", "label": "QA gateway", "reason": "no API key from the gateway's owner yet"}],
                               previous=previous, now=datetime(2026, 12, 11, tzinfo=timezone.utc))

    def test_counts_and_differences(self):
        status = self.build(FakeGateway())
        dev = status["gateways"][0]
        provider = dev["providers"]["default"]
        self.assertEqual(provider["udtDefinitions"], 2)  # Forge's own _StudioVerify folder is left out
        self.assertEqual(provider["instancesByType"], {"UPS/UPS_Base": 2})
        self.assertEqual(provider["differentFromLibrary"], ["UPS/UPS_Base"])
        self.assertEqual(provider["onlyOnGateway"], ["UPS/UPS_Local"])
        self.assertEqual(provider["changedProperties"], {"engUnit": 1})
        self.assertEqual(dev["devices"], {"count": 2, "enabled": 1, "healthy": 1, "byType": {"ModbusTcp": 2}})
        self.assertEqual(dev["projects"], {"count": 1, "perspectiveViews": 3})
        self.assertEqual(status["gateways"][1]["state"], "not set up")

    def test_summary_only(self):
        status = self.build(FakeGateway())
        for text in (json.dumps(status), daily.markdown(status)):
            for name in SECRET_NAMES:
                self.assertNotIn(name, text)

    def test_a_failed_part_does_not_stop_the_rest(self):
        status = self.build(FakeGateway(broken={"resources"}))
        dev = status["gateways"][0]
        self.assertEqual(dev["state"], "partly read")
        self.assertIn("providers", dev)
        self.assertTrue(any("403" in p for p in dev["problems"]))
        everything = self.build(FakeGateway(broken={"status", "providers", "resources", "project_names"}))
        self.assertEqual(everything["gateways"][0]["state"], "unreachable")

    def test_markdown_and_files(self):
        first = self.build(FakeGateway())
        text = daily.markdown(first, first)
        self.assertIn("### Dev gateway: read", text)
        self.assertIn("Differ from the library (1): `UPS/UPS_Base`", text)
        self.assertIn("QA gateway: not set up", text)
        with tempfile.TemporaryDirectory() as folder:
            latest = daily.write(Path(folder), first, None)
            self.assertEqual(latest.name, "latest.md")
            self.assertTrue((Path(folder) / "2026-12-11.json").is_file())
            self.assertEqual(daily.load_previous(Path(folder))["format"], daily.FORMAT)

    def test_dev_and_qa_addresses_come_from_dotenv(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, ".env").write_text("STUDIO_PORT=8420\nDEV_GATEWAY_URL=http://10.1.2.3:8088\nQA_GATEWAY_URL=\nOTHER=x\n", encoding="utf-8")
            with mock.patch.object(cli, "ROOT", Path(folder)), mock.patch.dict("os.environ", {}, clear=True):
                env = cli._with_dotenv()
        self.assertEqual(env.get("FORGE_DEV_URL"), "http://10.1.2.3:8088")
        self.assertNotIn("FORGE_QA_URL", env)
        self.assertNotIn("OTHER", env)


if __name__ == "__main__":
    unittest.main()
