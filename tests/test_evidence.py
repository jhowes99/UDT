import json
import tempfile
import unittest
from pathlib import Path

from dcstudio.evidence import (
    LOCALLY_VERIFIED,
    READY_FOR_QA,
    REVIEW_REQUIRED,
    VALIDATION_FAILED,
    EngineeringStore,
    compare_documents,
    export_zip,
    findings_for,
    impact,
    local_state,
    regress,
    reuse_suggestions,
    write_evidence,
)
from dcstudio.ignition import index_types, parse_document


def udt(name, parent="", tags=None):
    node = {"name": name, "tagType": "UdtType", "tags": tags or [{"name": "Load", "tagType": "AtomicTag", "dataType": "Float4", "valueSource": "memory", "readOnly": True}]}
    if parent:
        node["typeId"] = parent
    return node


def document(*types):
    return {"name": "_types_", "tagType": "Folder", "tags": list(types)}


def report(status="pass", ready=True, production=False):
    return {
        "builtAt": "2026-12-07T12:00:00-05:00",
        "typeCount": 1,
        "sha256": "abc",
        "readyForTest": ready,
        "productionReady": production,
        "checks": [
            {"id": "structure", "title": "Structure", "status": status, "summary": "structure", "details": []},
            {"id": "rules", "title": "Rules", "status": "pass", "summary": "rules", "details": []},
            {"id": "addresses", "title": "Addresses", "status": "pass", "summary": "addresses", "details": []},
            {"id": "equipment", "title": "Equipment", "status": "pass", "summary": "equipment", "details": []},
            {"id": "sandbox", "title": "Sandbox", "status": "pass" if ready else "skipped", "summary": "sandbox", "details": []},
        ],
    }


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = EngineeringStore(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_snapshot_persists_and_is_not_overwritten_by_a_later_edit(self):
        original = document(udt("UPS"))
        saved = self.store.save_snapshot(original, source="synthetic", role="baseline", git={"commit": "unknown", "branch": "unknown", "status": "unknown"})
        original["tags"][0]["tags"][0]["dataType"] = "Float8"
        again = EngineeringStore(Path(self.tmp.name))
        loaded = again.load_snapshot(saved["id"])
        self.assertEqual(loaded["document"]["tags"][0]["tags"][0]["dataType"], "Float4")
        self.assertEqual(loaded["inventory"]["typeCount"], 1)
        self.assertEqual(loaded["source"], "synthetic")
        self.assertTrue(loaded["checksum"])

    def test_compare_names_a_data_type_change_as_potential_drift(self):
        before = parse_document(document(udt("UPS")))
        after_doc = document(udt("UPS"))
        after_doc["tags"][0]["tags"][0]["dataType"] = "Float8"
        result = compare_documents(before, parse_document(after_doc))
        self.assertEqual(result["counts"]["potential drift"], 1)
        self.assertIn("Nothing was changed", result["note"])

    def test_missing_parent_is_a_failed_finding_and_not_a_pass(self):
        found = findings_for(document(udt("Child", parent="Missing/Parent")))
        codes = [item["id"] for item in found]
        self.assertTrue(any("missing-type" in code for code in codes))
        self.assertTrue(any(item["severity"] == "Error" and item["status"] == "failed" for item in found))
        self.assertFalse(any(item["status"] == "passed" for item in found))

    def test_cycle_is_reported(self):
        found = findings_for(document(udt("A", parent="B"), udt("B", parent="A")))
        self.assertTrue(any("inheritance-cycle" in item["id"] for item in found))

    def test_states_do_not_call_a_local_pass_a_release(self):
        self.assertEqual(local_state(report("fail", ready=False)), VALIDATION_FAILED)
        warned = report()
        warned["checks"][2]["status"] = "warn"
        self.assertEqual(local_state(warned), REVIEW_REQUIRED)
        self.assertEqual(local_state(report()), LOCALLY_VERIFIED)
        self.assertEqual(local_state(report(production=True)), READY_FOR_QA)

    def test_failed_build_still_writes_evidence_and_regression_sees_it(self):
        folder = Path(self.tmp.name) / "build-1"
        first = write_evidence(report(), document(udt("UPS")), folder, self.store, source="synthetic")
        self.assertTrue((folder / "summary.md").is_file())
        self.assertTrue((folder / "junit.xml").is_file())
        self.assertEqual(first["publishing"]["status"], "not_published")
        self.assertNotIn("token", (folder / "checksums.sha256").read_text(encoding="utf-8").lower())
        failed = report("fail", ready=False)
        write_evidence(failed, document(udt("UPS", parent="Missing/Parent")), Path(self.tmp.name) / "build-2", self.store, source="synthetic")
        saved = json.loads((self.store.runs / "build-2.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["checks"][0]["id"], "structure")
        self.assertEqual(saved["state"], VALIDATION_FAILED)
        regression = json.loads((Path(self.tmp.name) / "build-2" / "regression-results.json").read_text(encoding="utf-8"))
        self.assertIn("structure", regression["newlyFailing"])
        third = write_evidence(report(), document(udt("UPS")), Path(self.tmp.name) / "build-3", self.store, source="synthetic")
        resolved = json.loads((Path(self.tmp.name) / "build-3" / "regression-results.json").read_text(encoding="utf-8"))
        self.assertIn("structure", resolved["newlyPassing"])
        self.assertEqual(third["state"], LOCALLY_VERIFIED)
        restarted = EngineeringStore(Path(self.tmp.name))
        self.assertEqual(len(restarted.list_runs()), 3)
        zip_bytes = export_zip(folder)
        self.assertTrue(zip_bytes.startswith(b"PK"))

    def test_reuse_and_impact_stay_inside_the_document(self):
        doc = document(udt("Device"), udt("UPS", parent="Device"))
        types = index_types(parse_document(doc))
        suggestions = reuse_suggestions(types, "UPS")
        self.assertEqual(suggestions[0]["suggestion"], "Existing definition available.")
        self.assertEqual(reuse_suggestions(types, "no-such-pump")[0]["suggestion"], "No matching resource found in the imported inventory.")
        related = impact(types, "Device")
        self.assertEqual(related["directChildren"], ["UPS"])
        self.assertIn("not imported", related["scope"])

    def test_baseline_difference_is_unknown_until_a_snapshot_exists(self):
        folder = Path(self.tmp.name) / "build-a"
        write_evidence(report(), document(udt("UPS")), folder, self.store, source="synthetic")
        differences = json.loads((folder / "resource-differences.json").read_text(encoding="utf-8"))
        self.assertEqual(differences["status"], "unknown")
        self.store.save_snapshot(document(udt("UPS")), source="synthetic", role="baseline")
        changed = document(udt("UPS"))
        changed["tags"][0]["tags"][0]["dataType"] = "Int4"
        folder2 = Path(self.tmp.name) / "build-b"
        write_evidence(report(), changed, folder2, self.store, source="synthetic")
        compared = json.loads((folder2 / "resource-differences.json").read_text(encoding="utf-8"))
        self.assertEqual(compared["status"], "compared")
        self.assertGreater(compared["counts"]["potential drift"], 0)
