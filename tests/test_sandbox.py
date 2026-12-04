import copy
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path

from dcstudio.equipment import load_library
from dcstudio.gateway import GatewayError, SandboxGateway, compare_export, provider_is_empty, verify_in_sandbox
from dcstudio.ignition import index_types, load_document
from dcstudio.package import build_package
from dcstudio.sites import load_site, resolve_site

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "ups-synthetic"
# Captured from the 8.3.6 sandbox after importing the synthetic UPS package.
EXPORT = json.loads((Path(__file__).parent / "fixtures" / "sandbox-export-ups-synthetic.json").read_text(encoding="utf-8"))
EMPTY = {"name": "", "tagType": "Provider", "tags": [{"name": "_types_", "tagType": "Folder"}]}


def find(node, path):
    for name in path.split("/"):
        node = next(child for child in node["tags"] if child["name"] == name)
    return node


class FakeGateway:
    url = "http://127.0.0.1:18088"

    def __init__(self, exports, results=None, state="RUNNING"):
        self.exports = list(exports)
        self.results = list(results or [{"successCount": 3, "failureCount": 0, "failures": []}, {"successCount": 4, "failureCount": 0, "failures": []}])
        self.state = state
        self.imported = []

    def status(self):
        return self.state

    def export_tags(self, provider):
        return copy.deepcopy(self.exports.pop(0))

    def import_tags(self, provider, data, collision_policy="Abort"):
        self.imported.append((json.loads(data), collision_policy))
        return self.results.pop(0)


class SandboxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.package = Path(self.tmp.name) / "pkg"
        document = load_document(EXAMPLE / "udts.json")
        types = index_types(document)
        site = load_site(EXAMPLE / "site.json")
        plan = resolve_site(site, document, types, load_library(ROOT / "library" / "equipment"))
        build_package(self.package, plan, site, document, types)
        self.udts = json.loads((self.package / "udts.json").read_text(encoding="utf-8"))
        self.tags = json.loads((self.package / "tags.json").read_text(encoding="utf-8"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_gateway_export_matches_package(self):
        self.assertEqual(compare_export(self.udts, self.tags, EXPORT), [])

    def test_lost_override_is_reported(self):
        export = copy.deepcopy(EXPORT)
        del find(export, "Electrical/UPS/UPS_A2/LoadPercent")["engHigh"]
        self.assertEqual(
            compare_export(self.udts, self.tags, export),
            [{"path": "Electrical/UPS/UPS_A2/LoadPercent.engHigh", "kind": "missing", "expected": 110}],
        )

    def test_changed_member_and_missing_instance_are_reported(self):
        export = copy.deepcopy(EXPORT)
        find(export, "_types_/UPS/UPS_Standard/InputVoltage")["readOnly"] = False
        find(export, "Electrical/UPS")["tags"].pop(0)
        kinds = {(item["path"], item["kind"]) for item in compare_export(self.udts, self.tags, export)}
        self.assertEqual(kinds, {("_types_/UPS/UPS_Standard/InputVoltage.readOnly", "changed"), ("Electrical/UPS/UPS_A1", "missing")})

    def test_bare_members_count_only_inside_instances(self):
        export = copy.deepcopy(EXPORT)
        find(export, "Electrical/UPS")["tags"].append({"name": "Stray", "tagType": "AtomicTag"})
        self.assertEqual(compare_export(self.udts, self.tags, export), [{"path": "Electrical/UPS/Stray", "kind": "unexpected", "actual": "AtomicTag"}])

    def test_empty_provider(self):
        self.assertTrue(provider_is_empty(EMPTY))
        self.assertFalse(provider_is_empty(EXPORT))

    def test_verify_imports_types_first_with_abort(self):
        gateway = FakeGateway([EMPTY, EXPORT])
        report = verify_in_sandbox(self.package, gateway)
        self.assertTrue(report["passed"])
        self.assertFalse(report["productionReady"])
        self.assertEqual([policy for _, policy in gateway.imported], ["Abort", "Abort"])
        self.assertEqual(gateway.imported[0][0]["name"], "_types_")
        self.assertEqual(report["gateway"]["scope"], "sandbox")

    def test_verify_refuses_non_empty_provider(self):
        gateway = FakeGateway([EXPORT])
        with self.assertRaisesRegex(GatewayError, "not empty"):
            verify_in_sandbox(self.package, gateway)
        self.assertEqual(gateway.imported, [])

    def test_verify_fails_on_import_failures_despite_http_200(self):
        failure = {"successCount": 2, "failureCount": 1, "failures": [{"quality": "Bad", "qualitySubCode": 527, "diagnosticMessage": "exists"}]}
        gateway = FakeGateway([EMPTY], results=[failure])
        report = verify_in_sandbox(self.package, gateway)
        self.assertFalse(report["passed"])
        self.assertEqual(len(gateway.imported), 1)
        self.assertEqual(report["differences"], [])

    def test_verify_needs_running_gateway(self):
        with self.assertRaisesRegex(GatewayError, "not RUNNING"):
            verify_in_sandbox(self.package, FakeGateway([EMPTY], state="STARTING"))

    def test_only_loopback_gateways(self):
        for url in ("http://10.1.1.20:8088", "https://gateway.example.com", "http://127.0.0.2.example.com:8088"):
            with self.assertRaises(GatewayError):
                SandboxGateway(url, "token")
        SandboxGateway("http://localhost:18088", "token")

    def test_errors_do_not_echo_the_token(self):
        def opener(request, timeout):
            self.assertEqual(request.get_header("X-ignition-api-token"), "s3cret-token")
            raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"forbidden"))

        with self.assertRaises(GatewayError) as caught:
            SandboxGateway("http://127.0.0.1:18088", "s3cret-token", opener=opener).export_tags("default")
        self.assertIn("HTTP 403", str(caught.exception))
        self.assertNotIn("s3cret-token", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
