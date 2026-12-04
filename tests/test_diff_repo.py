import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from dcstudio.diff import diff_documents, summarize
from dcstudio.ignition import load_document
from dcstudio.repo import RepoError, commit, head_text, library_target
from dcstudio.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-electrical.json"
UPS = "DataCenter/Electrical/UPS/UPS"


class DiffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ws = Workspace(LIBRARY, Path(self.temp.name) / "edited.json", [])

    def tearDown(self):
        self.temp.cleanup()

    def test_same_document_has_no_changes(self):
        self.assertEqual(diff_documents(load_document(LIBRARY), self.ws.root), [])

    def test_changes_read_per_member_and_parameter(self):
        self.ws.apply({"op": "setMember", "typeId": UPS, "path": "Output/LoadPercent", "field": "dataType", "value": "Float8"})
        self.ws.apply({"op": "setParameter", "typeId": UPS, "key": "Room", "dataType": "String", "value": "Hall A"})
        self.ws.apply({"op": "addType", "parent": UPS, "name": "UPS_Child"})
        changes = diff_documents(load_document(LIBRARY), self.ws.root)
        self.assertIn({"type": UPS, "kind": "member-changed", "what": "Output/LoadPercent dataType", "before": "Float4", "after": "Float8"}, changes)
        self.assertIn({"type": UPS, "kind": "parameter-added", "what": "Room", "before": None, "after": "Hall A"}, changes)
        self.assertEqual(summarize(changes)["type-added"], 1)


class DriftTests(unittest.TestCase):
    def test_stubs_and_studio_folder_are_not_drift(self):
        from dcstudio.drift import drift
        from dcstudio.ignition import parse_document

        mine = parse_document({"name": "_types_", "tagType": "Folder", "tags": [
            {"name": "Base", "tagType": "UdtType", "tags": [{"name": "A", "tagType": "AtomicTag", "dataType": "Float4"}]},
            {"name": "Child", "tagType": "UdtType", "typeId": "Base", "tags": [{"name": "B", "tagType": "AtomicTag", "dataType": "Int4"}]},
        ]})
        export = {"name": "", "tagType": "Provider", "tags": [{"name": "_types_", "tagType": "Folder", "tags": [
            {"name": "Base", "tagType": "UdtType", "tags": [{"name": "A", "tagType": "AtomicTag", "dataType": "Float8"}]},
            {"name": "Child", "tagType": "UdtType", "typeId": "Base", "tags": [{"name": "A", "tagType": "AtomicTag"}, {"name": "B", "tagType": "AtomicTag", "dataType": "Int4"}]},
            {"name": "Theirs", "tagType": "UdtType"},
            {"name": "_StudioVerify", "tagType": "Folder", "tags": [{"name": "X", "tagType": "UdtType"}]},
        ]}]}
        result = drift(export, mine)
        self.assertEqual(result["onlyOnGateway"], ["Theirs"])
        self.assertEqual(result["changes"], [{"type": "Base", "kind": "member-changed", "what": "A dataType", "before": "Float8", "after": "Float4"}])


@unittest.skipIf(shutil.which("git") is None, "git is not installed")
class RepoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for args in (["init", "-q"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "Test"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        (self.root / "other.txt").write_text("work in progress\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_only_library_files_can_be_written(self):
        for bad in ("work/x.json", "../x.json", "library/udts/x.txt", "library/udts/x.addresses.json"):
            with self.assertRaises(RepoError):
                library_target(self.root, bad)

    def test_commit_writes_only_the_named_files(self):
        target = library_target(self.root, "library/udts/site.json")
        result = commit(self.root, target, {"name": "_types_", "tagType": "Folder", "tags": []}, {"format": "x", "records": {"T": {}}}, "Add site UDTs")
        self.assertTrue(result["committed"])
        self.assertEqual(result["files"], ["library/udts/site.json", "library/udts/site.addresses.json"])
        self.assertEqual(json.loads(head_text(self.root, target))["name"], "_types_")
        status = subprocess.run(["git", "-C", str(self.root), "status", "--porcelain"], capture_output=True, text=True).stdout
        self.assertIn("?? other.txt", status)
        again = commit(self.root, target, {"name": "_types_", "tagType": "Folder", "tags": []}, None, "No change")
        self.assertFalse(again["committed"])
        with self.assertRaises(RepoError):
            commit(self.root, target, {}, None, "x")


if __name__ == "__main__":
    unittest.main()
