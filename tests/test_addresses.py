import json
import tempfile
import unittest
from pathlib import Path

from dcstudio.addresses import AddressBook, AddressError, sidecar, unverified_addresses
from dcstudio.build import verify_and_build
from dcstudio.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-electrical.json"
PARENT = "DataCenter/Electrical/UPS/UPS_Modbus"
CHILD = "DataCenter/Electrical/UPS/UPS_Modbus_TestModel"
SOURCE = {"document": "test-map.pdf", "sha256": "ab" * 32, "page": 4, "line": "Input voltage L1  HRF100  V", "kind": "ignition-modbus"}


class AddressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.save = Path(self.temp.name) / "edited.json"
        self.ws = Workspace(LIBRARY, self.save, [])
        self.ws.apply({"op": "addType", "parent": PARENT, "name": "UPS_Modbus_TestModel"})

    def tearDown(self):
        self.temp.cleanup()

    def rows(self):
        return {row["key"]: row for row in self.ws.type_detail(CHILD)["addresses"]}

    def test_child_lists_every_inherited_address_as_empty(self):
        rows = self.rows()
        self.assertIn("Addr_Input_VoltageL1", rows)
        self.assertTrue(all(row["status"] == "empty" for row in rows.values()))

    def test_record_then_sign_off_then_change(self):
        self.ws.record_address(CHILD, "Addr_Input_VoltageL1", "HRF100", SOURCE)
        row = self.rows()["Addr_Input_VoltageL1"]
        self.assertEqual((row["value"], row["status"], row["setOn"]), ("HRF100", "unverified", CHILD))
        self.assertEqual(row["record"]["source"]["page"], 4)
        self.assertTrue(sidecar(self.save).exists())

        with self.assertRaises(AddressError):
            self.ws.verify_addresses(CHILD, ["Addr_Input_VoltageL1"], "")
        self.ws.verify_addresses(CHILD, ["Addr_Input_VoltageL1"], "Pat Tech", "map rev C")
        self.assertEqual(self.rows()["Addr_Input_VoltageL1"]["status"], "verified")

        self.ws.apply({"op": "setParameter", "typeId": CHILD, "key": "Addr_Input_VoltageL1", "dataType": "String", "value": "HRF102"})
        self.assertEqual(self.rows()["Addr_Input_VoltageL1"]["status"], "changed")
        with self.assertRaises(AddressError):
            self.ws.verify_addresses(CHILD, ["Addr_Input_VoltageL1"], "Pat Tech")

    def test_value_typed_without_a_source_cannot_be_signed_off(self):
        self.ws.apply({"op": "setParameter", "typeId": CHILD, "key": "Addr_Input_VoltageL1", "dataType": "String", "value": "HRF100"})
        self.assertEqual(self.rows()["Addr_Input_VoltageL1"]["status"], "no-source")
        with self.assertRaises(AddressError):
            self.ws.verify_addresses(CHILD, ["Addr_Input_VoltageL1"], "Pat Tech")
        with self.assertRaises(AddressError):
            self.ws.record_address(CHILD, "Addr_Input_VoltageL1", "HRF100", {"document": ""})

    def test_records_survive_a_restart(self):
        self.ws.record_address(CHILD, "Addr_Input_VoltageL1", "HRF100", SOURCE)
        self.ws.verify_addresses(CHILD, ["Addr_Input_VoltageL1"], "Pat Tech")
        self.ws.save()
        again = Workspace(LIBRARY, self.save, [])
        row = next(r for r in again.type_detail(CHILD)["addresses"] if r["key"] == "Addr_Input_VoltageL1")
        self.assertEqual((row["status"], row["record"]["verifiedBy"]), ("verified", "Pat Tech"))

    def test_build_counts_filled_addresses_without_sign_off(self):
        self.ws.record_address(CHILD, "Addr_Input_VoltageL1", "HRF100", SOURCE)
        document = self.ws.export_type(CHILD)
        out = Path(self.temp.name) / "build"
        report = verify_and_build(document, [], out, "2026-12-03T00:00:00", None, addresses=self.ws.addresses)
        addresses = next(check for check in report["checks"] if check["id"] == "addresses")
        self.assertIn("no named sign-off", addresses["summary"])
        self.assertIn({"where": CHILD, "parameter": "Addr_Input_VoltageL1", "value": "HRF100", "status": "unverified"}, addresses["details"])
        self.assertFalse(report["productionReady"])

    def test_without_records_every_filled_address_is_unsigned(self):
        types = {CHILD: self.ws.types()[CHILD]}
        self.ws.apply({"op": "setParameter", "typeId": CHILD, "key": "Addr_Input_VoltageL1", "dataType": "String", "value": "HRF100"})
        types = {CHILD: self.ws.types()[CHILD]}
        self.assertEqual(unverified_addresses(types, None)[0]["status"], "no-source")

    def test_bad_record_file_is_refused(self):
        bad = Path(self.temp.name) / "bad.addresses.json"
        bad.write_text(json.dumps({"format": "other"}), encoding="utf-8")
        with self.assertRaises(AddressError):
            AddressBook(bad)


if __name__ == "__main__":
    unittest.main()
