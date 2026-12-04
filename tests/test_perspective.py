import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from dcstudio.ignition import effective_node, index_types, load_document, members_of
from dcstudio.perspective import MODULE, PREVIEW_PAGE, PROJECT, build, build_view, class_of, classes, project_archive, read_views, view_path, writes

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-all.json"
UPS = "DataCenter/Electrical/UPS/UPS"


class FakeGateway:
    url = "http://127.0.0.1:18088"

    def __init__(self, drop=None):
        self.projects = {}
        self.drop = drop

    def renew_trial(self):
        return ""

    def project_names(self):
        return list(self.projects)

    def create_project(self, name, title, description):
        self.projects[name] = project_archive({"title": title, "description": description}, {})

    def export_project(self, name):
        return self.projects[name]

    def import_project(self, name, archive, overwrite=False):
        if self.drop:
            source = zipfile.ZipFile(io.BytesIO(archive))
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as target:
                for item in source.namelist():
                    if self.drop not in item:
                        target.writestr(item, source.read(item))
            archive = out.getvalue()
        self.projects[name] = archive
        return {"success": True}


class ViewTests(unittest.TestCase):
    def setUp(self):
        self.types = index_types(load_document(LIBRARY))

    def test_one_class_per_kind_not_protocol_variants(self):
        found = classes(self.types)
        self.assertIn(UPS, found)
        self.assertFalse([t for t in found if t.endswith(("_Modbus", "_SNMP", "_MQTT", "_BACnet"))])
        self.assertEqual(class_of(self.types, "DataCenter/Electrical/UPS/UPS_SNMP_RFC1628", found), UPS)

    def test_every_member_is_read_through_the_tag_path_parameter(self):
        view = build_view(self.types, UPS)
        text = json.dumps(view)
        for member in members_of(effective_node(self.types, UPS)):
            if member.tag_type == "AtomicTag":
                self.assertIn('"{path}/' + member.path + '"', text)
        self.assertEqual(view["params"], {"tagPath": ""})
        self.assertNotIn('"mode": "direct"', text)

    def test_views_never_write(self):
        for type_id in classes(self.types):
            self.assertEqual(writes(build_view(self.types, type_id)), [], type_id)
        view = build_view(self.types, UPS)
        view["root"]["children"].append({"type": "ia.input.button", "meta": {"name": "Reset"}, "events": {"onActionPerformed": {}}})
        self.assertEqual(len(writes(view)), 2)

    def test_archive_round_trip(self):
        views = {view_path(UPS): build_view(self.types, UPS)}
        archive = project_archive({"title": "t"}, views, {"/": view_path(UPS)})
        self.assertEqual(read_views(archive), views)
        names = zipfile.ZipFile(io.BytesIO(archive)).namelist()
        self.assertIn(f"{MODULE}/views/Faceplates/{UPS}/resource.json", names)
        self.assertIn(f"{MODULE}/page-config/config.json", names)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.types = index_types(load_document(LIBRARY))
        self.out = Path(tempfile.mkdtemp())

    def test_zip_without_sandbox(self):
        report = build(self.types, self.out)
        self.assertEqual(report["sandbox"]["status"], "skipped")
        downloaded = read_views(Path(report["zip"]).read_bytes())
        self.assertEqual(len(downloaded), len(classes(self.types)))
        self.assertNotIn(PREVIEW_PAGE, downloaded)

    def test_sandbox_pass_and_preview(self):
        gateway = FakeGateway()
        report = build(self.types, self.out, gateway, "DataCenter/Electrical/PDU/PDU_SNMP")
        self.assertEqual(report["sandbox"]["status"], "pass", report["sandbox"])
        self.assertEqual(report["sandbox"]["previewClass"], "DataCenter/Electrical/PDU/PDU")
        self.assertIn(PREVIEW_PAGE, read_views(gateway.projects[PROJECT]))

    def test_view_lost_by_the_gateway_fails(self):
        report = build(self.types, self.out, FakeGateway(drop="UPS/UPS/view.json"))
        self.assertEqual(report["sandbox"]["status"], "fail")
        self.assertEqual(report["sandbox"]["missing"], [view_path(UPS)])


if __name__ == "__main__":
    unittest.main()
