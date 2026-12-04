import json
import shutil
import tempfile
import unittest
from pathlib import Path

from dcstudio.approvals import ApprovalError, contract_hash, decide, history
from dcstudio.equipment import load_library
from dcstudio.ignition import effective_node, index_types, load_document
from dcstudio.match import match_type

ROOT = Path(__file__).resolve().parents[1]
EQUIPMENT = ROOT / "library" / "equipment"
UDTS = ROOT / "library" / "udts" / "datacenter-all.json"
PDU = "datacenter.electrical.pdu"


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name) / "library" / "equipment"
        shutil.copytree(EQUIPMENT, self.dir)

    def tearDown(self):
        self.temp.cleanup()

    def status(self, definition_id):
        return next(d.approval_status for d in load_library(self.dir, recursive=True) if d.id == definition_id)

    def test_shipped_definitions_are_drafts(self):
        self.assertTrue(all(d.approval_status == "draft" for d in load_library(EQUIPMENT, recursive=True)))

    def test_approve_needs_a_name_a_reason_and_the_tick(self):
        with self.assertRaises(ApprovalError):
            decide(self.dir, PDU, "approve", "", "reviewed at design review", True)
        with self.assertRaises(ApprovalError):
            decide(self.dir, PDU, "approve", "Pat Tech", "ok", True)
        with self.assertRaises(ApprovalError):
            decide(self.dir, PDU, "approve", "Pat Tech", "reviewed at design review", False)
        self.assertEqual(self.status(PDU), "draft")
        self.assertEqual(history(self.dir), [])

    def test_approve_then_revoke_is_logged(self):
        before = json.loads((self.dir / "datacenter" / f"{PDU}.json").read_text(encoding="utf-8"))
        entry = decide(self.dir, PDU, "approve", "Pat Tech", "reviewed at design review", True)
        self.assertEqual(self.status(PDU), "approved")
        self.assertEqual(entry["contractSha256"], contract_hash(before))
        with self.assertRaises(ApprovalError):
            decide(self.dir, PDU, "approve", "Pat Tech", "reviewed at design review", True)
        decide(self.dir, PDU, "revoke", "Pat Tech", "point list needs breaker status", True)
        self.assertEqual(self.status(PDU), "draft")
        self.assertEqual([e["action"] for e in history(self.dir)], ["approve", "revoke"])

    def test_approved_definition_lets_matching_udts_pass(self):
        types = index_types(load_document(UDTS))
        node = effective_node(types, "DataCenter/Electrical/PDU/PDU_Modbus")
        self.assertFalse(match_type("PDU_Modbus", node, load_library(self.dir, recursive=True)).production_export_allowed)
        decide(self.dir, PDU, "approve", "Pat Tech", "reviewed at design review", True)
        result = match_type("PDU_Modbus", node, load_library(self.dir, recursive=True))
        self.assertEqual((result.classification, result.production_export_allowed), ("exact_match", True))

    def test_every_class_udt_matches_its_definition(self):
        types = index_types(load_document(UDTS))
        definitions = load_library(EQUIPMENT, recursive=True)
        for type_id in types:
            if type_id.endswith(("/Device", "_RFC1628")):
                continue
            result = match_type(type_id, effective_node(types, type_id), definitions)
            self.assertEqual(result.classification, "exact_match", (type_id, result.reasons[:2]))


if __name__ == "__main__":
    unittest.main()
