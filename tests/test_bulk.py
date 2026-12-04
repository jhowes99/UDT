import io
import json
import unittest
import zipfile
from pathlib import Path

from dcstudio.bulk import BulkError, plan_instances, read_table, sandbox_check, template_for
from dcstudio.ignition import index_types, load_document

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-electrical.json"
UPS = "DataCenter/Electrical/UPS/UPS_Modbus"


def xlsx(rows):
    """A minimal workbook with inline strings, like the ones Excel can open."""

    def cell(ref, value):
        return f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>'

    body = "".join(
        f'<row r="{r + 1}">' + "".join(cell(chr(65 + c) + str(r + 1), v) for c, v in enumerate(row)) + "</row>" for r, row in enumerate(rows)
    )
    sheet = f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{body}</sheetData></worksheet>'
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as book:
        book.writestr("xl/worksheets/sheet1.xml", sheet)
    return buffer.getvalue()


class FakeGateway:
    def __init__(self):
        self.provider = {"tags": []}

    def status(self):
        return "RUNNING"

    def import_tags(self, provider, data, policy):
        incoming = json.loads(data)
        nodes = [incoming] if incoming.get("name") == "_types_" else incoming["tags"]
        for node in nodes:
            self.provider["tags"] = [n for n in self.provider["tags"] if n["name"] != node["name"]] + [node]
        return {"successCount": len(nodes), "failureCount": 0, "failures": []}

    def export_tags(self, provider):
        return json.loads(json.dumps(self.provider))


class BulkTests(unittest.TestCase):
    def setUp(self):
        self.root = load_document(LIBRARY)
        self.types = index_types(self.root)

    def test_reads_semicolon_csv_and_xlsx_the_same(self):
        csv_rows = read_table("Name;UDT;Folder;DeviceName\nUPS_A1;UPS_Modbus;Hall A;ups-a1\n".encode("utf-8-sig"), "list.csv")
        xlsx_rows = read_table(xlsx([["Name", "UDT", "Folder", "DeviceName"], ["UPS_A1", "UPS_Modbus", "Hall A", "ups-a1"]]), "list.xlsx")
        self.assertEqual(csv_rows, xlsx_rows)
        self.assertEqual(csv_rows[0]["DeviceName"], "ups-a1")

    def test_old_excel_and_empty_files_are_refused(self):
        with self.assertRaises(BulkError):
            read_table(b"x", "list.xls")
        with self.assertRaises(BulkError):
            read_table(b"\n\n", "list.csv")

    def test_rows_become_instances_with_only_filled_parameters(self):
        rows = read_table(b"Name,UDT,Folder,DeviceName,Room\nUPS_A1,UPS_Modbus,Site1/Hall A,ups-a1,\n", "list.csv")
        plan = plan_instances(rows, self.types)
        self.assertEqual((plan["instanceCount"], plan["errors"]), (1, 0))
        site = plan["tags"]["tags"][0]
        node = site["tags"][0]["tags"][0]
        self.assertEqual(node["typeId"], UPS)
        self.assertEqual(node["parameters"], {"DeviceName": {"dataType": "String", "value": "ups-a1"}})
        self.assertTrue(any("device address" in i["message"] for i in plan["issues"]))

    def test_mistakes_are_reported_per_row(self):
        rows = read_table(
            b"Name,UDT,DeviceNmae\n"
            b"A,UPS_Modbus,x\n"
            b"B,NoSuchType,\n"
            b",UPS_Modbus,\n"
            b"C.1,UPS_Modbus,\n"
            b"D,UPS_Modbus,\n"
            b"D,UPS_Modbus,\n",
            "list.csv",
        )
        plan = plan_instances(rows, self.types)
        messages = {i["row"]: i["message"] for i in plan["issues"] if i["severity"] == "error"}
        self.assertIn("not a parameter", messages[2])
        self.assertIn("not in the open UDT list", messages[3])
        self.assertIn("Name is empty", messages[4])
        self.assertIn("characters", messages[5])
        self.assertIn("appears twice", messages[7])
        self.assertEqual(plan["instanceCount"], 1)

    def test_template_lists_every_parameter(self):
        header = template_for(UPS, self.types).splitlines()[0].split(",")
        self.assertEqual(header[:3], ["Name", "UDT", "Folder"])
        self.assertIn("DeviceName", header)
        self.assertIn("Addr_Input_VoltageL1", header)

    def test_sandbox_round_trip_compares_what_ignition_kept(self):
        rows = read_table(b"Name,UDT,DeviceName\nUPS_A1,UPS_Modbus,ups-a1\n", "list.csv")
        plan = plan_instances(rows, self.types)
        result = sandbox_check(plan, self.root, self.types, FakeGateway())
        self.assertEqual(result["status"], "pass", result)


if __name__ == "__main__":
    unittest.main()
