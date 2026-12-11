"""Release checks: the new validation rules and the five checks in dcstudio.release. No gateway needed."""

from __future__ import annotations

import io
import json
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dcstudio import cli, release  # noqa: E402
from dcstudio.ignition import index_types, load_document, parse_document  # noqa: E402
from dcstudio.validation import validate_types  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NEW_CODES = {"nested-self", "memory-device-point", "summary-alert-constant", "command-saved-on", "name-whitespace", "reference-missing"}

OPC = {"bindType": "parameter", "binding": "ns=1;s=[{DeviceName}]{Addr_X}"}


def opc(address: str, data_type: str = "Float4") -> dict:
    return {"valueSource": "opc", "dataType": data_type, "opcServer": "Ignition OPC UA Server",
            "opcItemPath": {"bindType": "parameter", "binding": "ns=1;s=[{DeviceName}]" + address}}


def types_doc(extra: list | None = None) -> dict:
    return {"name": "_types_", "tagType": "Folder", "tags": [
        {"name": "Base", "tagType": "UdtType", "parameters": {"DeviceName": {"dataType": "String", "value": "Dev1"}},
         "tags": [{"name": "Voltage_AB", "tagType": "AtomicTag", "valueSource": "memory", "dataType": "Float4"}]},
        {"name": "Meter", "tagType": "UdtType", "typeId": "Base",
         "parameters": {"Addr_Freq": {"dataType": "String", "value": "HR19050"}},
         "tags": [
             {"name": "Voltage_AB", "tagType": "AtomicTag", **opc("HR19000")},
             {"name": "Frequency", "tagType": "AtomicTag", "valueSource": "opc", "dataType": "Float4",
              "opcItemPath": {"bindType": "parameter", "binding": "ns=1;s=[{DeviceName}]{Addr_Freq}"}},
             {"name": "CB1_Closed", "tagType": "AtomicTag", **opc("HR37000", "Boolean")},
             {"name": "KFactor_A", "tagType": "AtomicTag", **opc("HR22300")},
         ]},
        *(extra or []),
    ]}


def tags_doc() -> list:
    return [{"name": "Site", "tagType": "Folder", "tags": [
        {"name": "M1", "tagType": "UdtInstance", "typeId": "Meter", "parameters": {"DeviceName": {"dataType": "String", "value": "MSB_M1"}}},
    ]}]


def backup(types: dict, tags: list, users: list | None = None, devices: dict | None = None) -> bytes:
    core = "config/resources/core/"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(core + "ignition/tag-type-definition/default/udts.json", json.dumps(types["tags"]))
        for folder in tags:
            z.writestr(core + f"ignition/tag-definition/default/{folder['name']}/udts.json", json.dumps(folder["tags"]))
        for name, driver in (devices or {"MSB_M1": "ModbusTcp", "Sim_Old": "ModbusTcp"}).items():
            z.writestr(core + f"com.inductiveautomation.opcua/device/{name}/config.json", json.dumps({"profile": {"type": driver}}))
            z.writestr(core + f"com.inductiveautomation.opcua/device/{name}/resource.json", json.dumps({"attributes": {"enabled": True}}))
        z.writestr(core + "ignition/user-source/default/users.json", json.dumps({"users": users or [
            {"username": "admin", "password": "[hash]", "roles": ["Administrator"]},
            {"username": "dev.person", "password": "[hash]", "roles": ["Administrator"]},
        ]}))
        z.writestr("db_backup_sqlite.idb", b"not read")
    return out.getvalue()


def workbook(sheets: dict[str, list[list[str]]]) -> bytes:
    """A minimal .xlsx with named sheets and inline strings."""

    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        entries, rels = [], []
        for index, (name, rows) in enumerate(sheets.items(), start=1):
            body = "".join(f'<row r="{r + 1}">' + "".join(f'<c r="{chr(65 + c)}{r + 1}" t="inlineStr"><is><t>{v}</t></is></c>' for c, v in enumerate(row)) + "</row>"
                           for r, row in enumerate(rows))
            z.writestr(f"xl/worksheets/sheet{index}.xml", f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData></worksheet>')
            entries.append(f'<sheet name="{name}" sheetId="{index}" r:id="rId{index}"/>')
            rels.append(f'<Relationship Id="rId{index}" Target="worksheets/sheet{index}.xml" Type="worksheet"/>')
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>{"".join(entries)}</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{"".join(rels)}</Relationships>')
    return out.getvalue()


def issues_for(document: dict) -> list:
    root = parse_document(document)
    return [i for i in validate_types(root, index_types(root)) if i.code in NEW_CODES]


class ValidationRules(unittest.TestCase):
    def test_library_has_none_of_the_new_issues(self):
        for path in sorted((ROOT / "library" / "udts").glob("*.json")):
            root = load_document(path)
            found = [i for i in validate_types(root, index_types(root)) if i.code in NEW_CODES]
            self.assertEqual(found, [], path.name)

    def test_udt_nested_in_itself(self):
        doc = {"name": "_types_", "tagType": "Folder", "tags": [
            {"name": "UPS", "tagType": "UdtType", "tags": [{"name": "Bypass", "tagType": "UdtInstance", "typeId": "UPS"}]},
            {"name": "A", "tagType": "UdtType", "tags": [{"name": "Inner", "tagType": "UdtInstance", "typeId": "B"}]},
            {"name": "B", "tagType": "UdtType", "tags": [{"name": "Back", "tagType": "UdtInstance", "typeId": "A"}]},
            {"name": "P", "tagType": "UdtType", "tags": [{"name": "Kid", "tagType": "UdtInstance", "typeId": "C"}]},
            {"name": "C", "tagType": "UdtType", "typeId": "P"},
            {"name": "Fine", "tagType": "UdtType", "tags": [{"name": "Meter", "tagType": "UdtInstance", "typeId": "B"}]},
        ]}
        found = [i for i in issues_for(doc) if i.code == "nested-self"]
        self.assertEqual(len(found), 3, found)
        self.assertTrue(any(i.where == "UPS/Bypass" for i in found))
        self.assertTrue(all("Fine" not in i.where for i in found))
        self.assertTrue(all(i.severity == "blocking" for i in found))

    def test_memory_device_point_summary_alert_and_commands(self):
        doc = {"name": "_types_", "tagType": "Folder", "tags": [{"name": "Breaker", "tagType": "UdtType", "tags": [
            {"name": "Current", "tagType": "AtomicTag", **opc("HR1")},
            {"name": "Breaker Position", "tagType": "AtomicTag", "valueSource": "memory", "dataType": "Int4"},
            {"name": "Summary_Alert", "tagType": "AtomicTag", "valueSource": "expr", "expression": "True"},
            {"name": "CMD_SE_A", "tagType": "AtomicTag", "valueSource": "memory", "value": 1},
            {"name": "CMD_SE_B", "tagType": "AtomicTag", "valueSource": "memory", "value": 0},
        ]}]}
        codes = sorted(i.code for i in issues_for(doc))
        self.assertEqual(codes, ["command-saved-on", "memory-device-point", "summary-alert-constant"])

    def test_base_type_with_memory_placeholders_is_fine(self):
        doc = {"name": "_types_", "tagType": "Folder", "tags": [{"name": "Base", "tagType": "UdtType", "tags": [
            {"name": "Switch Position", "tagType": "AtomicTag", "valueSource": "memory"},
        ]}]}
        self.assertEqual(issues_for(doc), [])

    def test_instance_overrides(self):
        doc = [types_doc(), *tags_doc()]
        doc[1]["tags"][0]["tags"] = [{"name": "Way1 Voltage Present", "tagType": "AtomicTag", "valueSource": "memory"},
                                     {"name": "CMD_Reset", "tagType": "AtomicTag", "value": True}]
        codes = sorted(i.code for i in issues_for({"name": "", "tagType": "Folder", "tags": doc}))
        self.assertEqual(codes, ["command-saved-on", "memory-device-point"])

    def test_trailing_space_and_missing_reference(self):
        doc = {"name": "_types_", "tagType": "Folder", "tags": [
            {"name": "Alarm_Control", "tagType": "UdtType", "tags": [{"name": "Setpoint", "tagType": "AtomicTag"}]},
            {"name": "SES", "tagType": "UdtType", "parameters": {"Room ": {"dataType": "String"}}, "tags": [
                {"name": "ERMS_Active ", "tagType": "AtomicTag"},
                {"name": "AC", "tagType": "UdtInstance", "typeId": "Alarm_Control"},
                {"name": "Temp", "tagType": "AtomicTag", "alarms": [{"name": "High", "mode": "AboveValue",
                    "setpointA": {"bindType": "Tag", "value": "{[.]AC/Setpoint_Alt}"}}]},
                {"name": "Ok", "tagType": "AtomicTag", "valueSource": "expr", "expression": "{[.]AC/Setpoint} > 1 && {[.]../Outside}"},
            ]},
        ]}
        found = issues_for(doc)
        self.assertEqual(sorted(i.code for i in found), ["name-whitespace", "name-whitespace", "reference-missing"])
        self.assertIn("Setpoint_Alt", [i for i in found if i.code == "reference-missing"][0].message)


class Loading(unittest.TestCase):
    def test_backup_reads_types_tags_devices_and_user_names_only(self):
        export = release.load_export(backup(types_doc(), tags_doc()), "psk.gwbk")
        self.assertEqual(export.kind, "backup")
        self.assertIn("Meter", export.types)
        self.assertEqual([p for p, _ in release.instances(export.root)], ["Site/M1"])
        self.assertEqual([d["name"] for d in export.devices], ["MSB_M1", "Sim_Old"])
        self.assertEqual(export.users[1], {"source": "default", "username": "dev.person", "roles": ["Administrator"]})
        self.assertNotIn("password", json.dumps(export.users))
        self.assertNotIn("db_backup_sqlite.idb", export.raw)

    def test_json_export(self):
        export = release.load_export(json.dumps(types_doc()).encode(), "udts.json")
        self.assertEqual(export.summary()["types"], 2)
        with self.assertRaises(release.ReleaseError):
            release.load_export(b"{nope", "bad.json")


class PointsList(unittest.TestCase):
    def setUp(self):
        self.export = release.load_export(backup(types_doc(), tags_doc()), "psk.gwbk")

    def check(self, csv_text: str, **kw):
        return release.points_check(self.export, "Meter", csv_text.encode(), "points.csv", **kw)

    def test_point_by_point(self):
        r = self.check("Title,,,\nKey Name,Register,Data Type,C/E\nVoltage_AB,19000,FLOAT,C\nFrequency,19051,FLOAT,C\n"
                       "CB1_Closed,37000,FLOAT,C\nKFactor_A,,FLOAT,E\nCurrent_N,19018,FLOAT,C\n")
        status = {row["point"] or row["member"]: row["status"] for row in r["rows"]}
        self.assertEqual(r["columns"]["point"], "Key Name")
        self.assertEqual(r["columns"]["available"], "C/E")
        self.assertEqual(status["Voltage_AB"], "match")
        self.assertEqual(status["Frequency"], "different register")
        self.assertEqual(status["CB1_Closed"], "different type")
        self.assertEqual(status["KFactor_A"], "mapped but not available")
        self.assertEqual(status["Current_N"], "not in UDT")
        self.assertIn("status", r["csv"].splitlines()[0])

    def test_offset(self):
        r = self.check("Point,Register\nVoltage_AB,18999\n", offset=1)
        self.assertEqual(r["rows"][0]["status"], "match")

    def test_xlsx_named_sheet(self):
        data = workbook({"Devices": [["Device", "IP"], ["M1", ""]], "Points": [["Point", "Register"], ["Voltage_AB", "19000"]]})
        self.assertEqual(release.read_sheet(data, "list.xlsx")[0], ["Devices", "Points"])
        r = release.points_check(self.export, "Meter", data, "list.xlsx", sheet="Points")
        self.assertEqual(r["sheet"], "Points")
        self.assertEqual(r["rows"][0]["status"], "match")


class Compare(unittest.TestCase):
    def test_compare_releases_with_renames(self):
        a = release.load_export(backup(types_doc(), tags_doc()), "10-06.gwbk")
        changed = types_doc()
        changed["tags"][1]["tags"][0]["opcItemPath"]["binding"] = "ns=1;s=[{DeviceName}]HR19002"
        changed["tags"][1]["tags"][2]["valueSource"] = "memory"
        del changed["tags"][1]["parameters"]["Addr_Freq"]
        tags = tags_doc()
        tags[0]["tags"][0]["name"] = "M2"
        b = release.load_export(backup(changed, tags), "10-07.gwbk")
        r = release.compare(a, b, release.parse_renames("M2=M1"))
        whats = {(row["what"], row["status"]) for row in r["rows"]}
        self.assertIn(("Voltage_AB address", "different"), whats)
        self.assertIn(("CB1_Closed source", "different"), whats)
        self.assertIn(("Addr_Freq", "only in A"), whats)
        self.assertFalse(any(row["kind"] == "instance" for row in r["rows"]), r["rows"])

    def test_alarm_report_and_changes(self):
        with_alarm = types_doc()
        with_alarm["tags"][1]["tags"][0]["alarms"] = [{"name": "High", "mode": "AboveValue", "setpointA": 480.0, "priority": "High"}]
        a = release.load_export(json.dumps(with_alarm).encode(), "a.json")
        self.assertEqual(release.alarm_report(a)["rows"][0]["alarm"], "High")
        with_alarm["tags"][1]["tags"][0]["alarms"][0]["setpointA"] = 500.0
        b = release.load_export(json.dumps(with_alarm).encode(), "b.json")
        r = release.alarm_report(a, b)
        self.assertEqual([(row["field"], row["status"]) for row in r["rows"]], [("setpointA", "changed")])


class ParentsAndClean(unittest.TestCase):
    def test_parent_table(self):
        export = release.load_export(json.dumps(types_doc()).encode(), "a.json")
        r = release.parent_check(export, b"UDT,Parent Data Type\nMeter,Base\nBase,Profile\nMeter,Base > Meter\nGone,Base\n", "parents.csv")
        self.assertEqual([row["status"] for row in r["rows"]], ["match", "different", "match", "not in release"])

    def test_clean_release(self):
        extra = [{"name": "Unused", "tagType": "UdtType"}]
        types = types_doc(extra)
        types["tags"][0]["tags"].append({"name": "Token", "tagType": "AtomicTag", "value": "x", "password": "hunter2"})
        export = release.load_export(backup(types, tags_doc()), "psk.gwbk")
        r = release.clean_check(export)
        found = {(f["area"], f["what"], f["status"]) for f in r["findings"]}
        self.assertIn(("UDTs", "Unused", "unused"), found)
        self.assertIn(("Device connections", "Sim_Old", "unused"), found)
        self.assertNotIn(("Device connections", "MSB_M1", "unused"), {(a, w, s) for a, w, s in found})
        self.assertEqual(sum(1 for a, _, _ in found if a == "Users"), 2)
        self.assertTrue(any(a == "Secrets" for a, _, _ in found))
        self.assertNotIn("hunter2", json.dumps(r))

    def test_definitions_only_file_reports_no_unused_udts(self):
        export = release.load_export((ROOT / "library" / "udts" / "datacenter-all.json").read_bytes(), "datacenter-all.json")
        r = release.clean_check(export)
        self.assertEqual(r["findings"], [])
        self.assertTrue(any("no tags" in note for note in r["notes"]))

    def test_cli_release_check(self):
        path = ROOT / "work" / "scratch" / "release-test.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(types_doc()), encoding="utf-8")
        try:
            out = io.StringIO()
            sys_stdout, sys.stdout = sys.stdout, out
            try:
                code = cli.main(["release", "check", str(path), "--json"])
            finally:
                sys.stdout = sys_stdout
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out.getvalue())["summary"]["types"], 2)
        finally:
            path.unlink()


if __name__ == "__main__":
    unittest.main()
