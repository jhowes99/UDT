import json
import tempfile
import unittest
from pathlib import Path

from dcstudio.ignition import index_types, members_of, parameter_keys, parse_document
from dcstudio.standards import StandardsError, alarm_json, apply, check, load_standards
from dcstudio.workspace import EditError, Workspace

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-all.json"
STANDARDS = ROOT / "library" / "standards"


def document():
    return parse_document({"name": "_types_", "tagType": "Folder", "tags": [
        {"name": "Pump", "tagType": "UdtType", "tags": [
            {"name": "Fault", "tagType": "AtomicTag", "dataType": "Boolean", "alarms": [{"name": "Site extra", "mode": "Equality", "setpointA": 1.0}]},
            {"name": "Speed", "tagType": "AtomicTag", "dataType": "Float4"},
            {"name": "Info", "tagType": "Folder", "tags": [{"name": "Model", "tagType": "AtomicTag", "dataType": "String"}]},
        ]},
    ]})


STANDARD = {
    "history": {"parameter": "HistoryProvider", "dataTypes": ["Boolean", "Float4"], "skipFolders": ["Info"]},
    "types": {"Pump": {"alarms": [
        {"member": "Fault", "name": "Pump fault", "mode": "Equality", "setpointA": 1, "priority": "High"},
        {"member": "Speed", "name": "Speed high", "mode": "AboveValue", "limit": {"parameter": "AlmSpeedHigh", "startingValue": "95"}, "priority": "Low"},
    ]}},
}


class StandardsTests(unittest.TestCase):
    def test_limit_uses_expression_binding(self):
        alarm = alarm_json(STANDARD["types"]["Pump"]["alarms"][1])
        self.assertEqual(alarm["setpointA"], {"bindType": "Expression", "value": "{AlmSpeedHigh}"})
        self.assertEqual(alarm_json(STANDARD["types"]["Pump"]["alarms"][0])["setpointA"], 1.0)

    def test_check_then_apply(self):
        types = index_types(document())
        codes = [issue.code for issue in check(types, STANDARD)]
        self.assertEqual(codes.count("alarm-standard-missing"), 2)
        self.assertIn("history-standard-missing", codes)
        result = apply(types, "Pump", STANDARD)
        self.assertEqual(result["parameters"], ["AlmSpeedHigh", "HistoryProvider"])
        self.assertEqual(result["historyTurnedOn"], 2)
        members = {member.path: member for member in members_of(types["Pump"])}
        self.assertEqual([alarm["name"] for alarm in members["Fault"].props["alarms"]], ["Site extra", "Pump fault"])
        self.assertNotIn("historyEnabled", members["Info/Model"].props)
        self.assertEqual(parameter_keys(types["Pump"])["AlmSpeedHigh"]["value"], "95")
        codes = sorted(issue.code for issue in check(types, STANDARD))
        self.assertEqual(codes, ["alarm-limit-starting-value", "history-provider-unset"])

    def test_apply_twice_does_not_duplicate(self):
        types = index_types(document())
        apply(types, "Pump", STANDARD)
        apply(types, "Pump", STANDARD)
        fault = next(member for member in members_of(types["Pump"]) if member.path == "Fault")
        self.assertEqual(len(fault.props["alarms"]), 2)

    def test_library_standard_loads_and_names_real_members(self):
        standards = load_standards(STANDARDS)
        types = index_types(parse_document(json.loads(LIBRARY.read_text(encoding="utf-8"))))
        for type_id, spec in standards["types"].items():
            self.assertIn(type_id, types)
            paths = {member.path for member in members_of(types[type_id])}
            for alarm in spec["alarms"]:
                self.assertIn(alarm["member"], paths, f"{type_id} {alarm['member']}")

    def test_bad_standard_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            Path(temp, "x.standards.json").write_text(json.dumps({"format": "dcstudio-standards/1", "types": {"A": {"alarms": [
                {"member": "B", "name": "C", "mode": "Sometimes", "setpointA": 1, "priority": "High"}]}}}), encoding="utf-8")
            with self.assertRaises(StandardsError):
                load_standards(Path(temp))

    def test_workspace_apply_all_is_one_undo_step(self):
        with tempfile.TemporaryDirectory() as temp:
            ws = Workspace(LIBRARY, Path(temp) / "x.json", [], load_standards(STANDARDS))
            ws.apply({"op": "applyStandard", "typeId": "*"})
            self.assertEqual(ws.last_result[0]["type"], "DataCenter/Common/Device")
            self.assertFalse([issue for issue in ws.issues(ws.types()) if issue.code.endswith("standard-missing")])
            ws.undo()
            self.assertTrue([issue for issue in ws.issues(ws.types()) if issue.code == "alarm-standard-missing"])
            with self.assertRaises(EditError):
                ws.apply({"op": "applyStandard", "typeId": "DataCenter/Electrical/UPS/UPS_Modbus"})


if __name__ == "__main__":
    unittest.main()
