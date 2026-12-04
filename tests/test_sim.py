import struct
import unittest
from pathlib import Path

from dcstudio.ignition import bind_parameters, binding_text, index_types, load_document, parse_document
from dcstudio.sim import SimError, plan
from dcstudio.validation import validate_types

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-all.json"


class BindingTests(unittest.TestCase):
    def test_parameter_text_becomes_a_binding(self):
        bound = bind_parameters("ns=1;s=[{DeviceName}]{Addr_Speed}")
        self.assertEqual(bound, {"bindType": "parameter", "binding": "ns=1;s=[{DeviceName}]{Addr_Speed}"})
        self.assertEqual(binding_text(bound), "ns=1;s=[{DeviceName}]{Addr_Speed}")

    def test_plain_text_and_bindings_are_left_alone(self):
        self.assertEqual(bind_parameters("ns=1;s=[Dev]HR1"), "ns=1;s=[Dev]HR1")
        bound = bind_parameters("{A}")
        self.assertIs(bind_parameters(bound), bound)

    def test_unbound_parameter_is_an_error(self):
        document = parse_document({"name": "_types_", "tagType": "Folder", "tags": [{"name": "Pump", "tagType": "UdtType", "parameters": {"Addr_Speed": {"dataType": "String", "value": "HR1"}}, "tags": [
            {"name": "Speed", "tagType": "AtomicTag", "valueSource": "opc", "dataType": "Float4", "opcItemPath": "ns=1;s=[Dev]{Addr_Speed}"},
        ]}]})
        codes = [issue.code for issue in validate_types(document, index_types(document))]
        self.assertIn("parameter-not-bound", codes)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.types = index_types(load_document(LIBRARY))

    def test_every_point_gets_a_demonstration_register(self):
        result = plan(self.types, "DataCenter/Electrical/UPS/UPS_Modbus")
        self.assertTrue(result["registers"]["demonstration"])
        self.assertTrue(result["points"])
        holding = result["registers"]["holdingRegisters"]
        for point in result["points"]:
            if point["address"].startswith("HRF"):
                start = int(point["address"][3:]) - 1
                value = struct.unpack(">f", struct.pack(">HH", holding[str(start)], holding[str(start + 1)]))[0]
                self.assertAlmostEqual(value, point["expected"], places=2)

    def test_addresses_do_not_overlap(self):
        used = set()
        for point in plan(self.types, "DataCenter/Electrical/UPS/UPS_Modbus")["points"]:
            self.assertNotIn(point["address"], used)
            used.add(point["address"])

    def test_snmp_type_is_refused(self):
        with self.assertRaises(SimError):
            plan(self.types, "DataCenter/Electrical/UPS/UPS_SNMP")


if __name__ == "__main__":
    unittest.main()
