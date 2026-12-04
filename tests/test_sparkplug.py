import json
import tempfile
import unittest
from pathlib import Path

from dcstudio.ignition import members_of
from dcstudio.sparkplug import SparkplugError, as_document, plan_udt, read_metrics
from dcstudio.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-electrical.json"
BIRTH = json.loads((ROOT / "examples" / "sparkplug" / "ups-dbirth.synthetic.json").read_text(encoding="utf-8"))
UPS = "DataCenter/Electrical/UPS/UPS"


class SparkplugTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ws = Workspace(LIBRARY, Path(self.temp.name) / "edited.json", [])

    def tearDown(self):
        self.temp.cleanup()

    def test_reads_numeric_and_named_types_and_skips_control_metrics(self):
        metrics = {m["name"]: m["dataType"] for m in read_metrics(BIRTH)}
        self.assertNotIn("bdSeq", metrics)
        self.assertNotIn("Device Control/Rebirth", metrics)
        self.assertEqual(metrics["Input/VoltageL1"], "Float4")
        self.assertEqual(metrics["Battery/ChargePercent"], "Float8")
        self.assertEqual(metrics["Status/EcoMode"], "Boolean")

    def test_reads_an_mqtt_engine_tag_export(self):
        export = {"tags": [{"name": "Input", "tagType": "Folder", "tags": [{"name": "VoltageL1", "tagType": "AtomicTag", "dataType": "Float4"}]}]}
        self.assertEqual(read_metrics(export), [{"name": "Input/VoltageL1", "dataType": "Float4"}])

    def test_nothing_usable_is_refused(self):
        with self.assertRaises(SparkplugError):
            read_metrics({"timestamp": 1})

    def test_plan_binds_parent_points_and_adds_the_rest(self):
        plan = plan_udt(read_metrics(BIRTH), "UPS_MQTT_Demo", UPS, self.ws.types())
        self.assertIn("Input/VoltageL1", plan["matched"])
        self.assertIn("Status/EcoMode", plan["added"])
        self.assertEqual(plan["retyped"], [{"path": "Battery/ChargePercent", "parent": "Float4", "device": "Float8"}])
        self.assertIn("Output/PowerKW", plan["unbound"])
        self.assertEqual(set(plan["node"]["parameters"]), {"MqttProvider", "SpGroup", "SpEdgeNode", "SpDevice"})

    def test_created_udt_reads_from_mqtt_engine_and_is_one_undo(self):
        plan = plan_udt(read_metrics(BIRTH), "UPS_MQTT_Demo", UPS, self.ws.types())
        self.ws.import_document(as_document(plan["node"], "DataCenter/Electrical/UPS"), "merge", "birth")
        node = self.ws.types()["DataCenter/Electrical/UPS/UPS_MQTT_Demo"]
        voltage = next(m for m in members_of(node) if m.path == "Input/VoltageL1")
        self.assertEqual(voltage.props["sourceTagPath"], {"bindType": "parameter", "binding": "[{MqttProvider}]Edge Nodes/{SpGroup}/{SpEdgeNode}/{SpDevice}/Input/VoltageL1"})
        self.assertEqual(node.type_id, UPS)
        self.assertFalse([i for i in self.ws.issues(self.ws.types()) if i.where.startswith("DataCenter/Electrical/UPS/UPS_MQTT_Demo") and i.severity in {"error", "blocking"}])
        self.ws.undo()
        self.assertNotIn("DataCenter/Electrical/UPS/UPS_MQTT_Demo", self.ws.types())

    def test_parent_that_already_has_sparkplug_parameters_is_not_redeclared(self):
        plan = plan_udt(read_metrics(BIRTH), "UPS_MQTT_Demo", "DataCenter/Electrical/UPS/UPS_MQTT", self.ws.types())
        self.assertNotIn("parameters", plan["node"])


if __name__ == "__main__":
    unittest.main()
