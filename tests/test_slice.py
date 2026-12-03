import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from dcstudio import cli
from dcstudio.equipment import definition_from_dict, load_library
from dcstudio.faceplate import check_faceplate, faceplate_from_dict, load_faceplates, preview
from dcstudio.ignition import effective_node, index_types, load_document, parse_node
from dcstudio.instances import instance_document
from dcstudio.package import PackageRefused, build_package, verify_package
from dcstudio.simulate import load_scenario, run_scenario
from dcstudio.sites import compare_sites, load_site, resolve_site
from dcstudio.validation import BLOCKING, ERROR, blocks_production, parameter_refs, validate_types

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "equipment"
FACEPLATES = ROOT / "library" / "faceplates"
EXAMPLE = ROOT / "examples" / "ups-synthetic"


def approved_definitions():
    raw = json.loads((LIBRARY / "electrical.ups.base.json").read_text(encoding="utf-8"))
    raw["approvalStatus"] = "approved"
    for mapping in raw["approvedMappings"]:
        mapping["verified"] = True
    return [definition_from_dict(raw, source="approved test copy")]


def codes(issues):
    return {issue.code for issue in issues}


def types_from(udt):
    document = parse_node({"name": "_types_", "tagType": "Folder", "tags": [udt]})
    return document, index_types(document)


class ValidationTest(unittest.TestCase):
    def test_parameter_reference_forms(self):
        self.assertEqual(parameter_refs("ns=1;s=[{Dev}]Point{Base+2}{Index|00}"), {"Dev", "Base", "Index"})
        self.assertEqual(parameter_refs("literal {{not}} a parameter"), set())
        self.assertEqual(parameter_refs({"bindType": "parameter", "binding": "{opcServer}"}), {"opcServer"})

    def test_undeclared_parameter_and_built_ins(self):
        document, types = types_from(
            {
                "name": "T",
                "tagType": "UdtType",
                "parameters": {"Dev": {"dataType": "String", "value": "D"}},
                "tags": [
                    {"name": "A", "tagType": "AtomicTag", "valueSource": "expr", "expression": "{Dev} + {InstanceName}"},
                    {"name": "B", "tagType": "AtomicTag", "valueSource": "expr", "expression": "{Missing}"},
                ],
            }
        )
        issues = validate_types(document, types)
        undeclared = [issue for issue in issues if issue.code == "undeclared-parameter"]
        self.assertEqual(len(undeclared), 1)
        self.assertIn("Missing", undeclared[0].message)

    def test_invalid_parameter_type_is_rejected(self):
        document, types = types_from({"name": "T", "tagType": "UdtType", "parameters": {"P": {"dataType": "Integer", "value": 1}}, "tags": []})
        self.assertIn("parameter-type", codes(validate_types(document, types)))

    def test_open_write_blocks_production(self):
        document, types = types_from({"name": "T", "tagType": "UdtType", "tags": [{"name": "SP", "tagType": "AtomicTag", "dataType": "Float4"}]})
        issues = validate_types(document, types)
        self.assertIn("write-open", codes(issues))
        self.assertTrue(blocks_production(issues))
        restricted = {
            "name": "T",
            "tagType": "UdtType",
            "tags": [
                {
                    "name": "SP",
                    "tagType": "AtomicTag",
                    "dataType": "Float4",
                    "writePermissions": {"type": "AnyOf", "securityLevels": [{"name": "Authenticated", "children": [{"name": "Roles", "children": [{"name": "Engineer", "children": []}]}]}]},
                }
            ],
        }
        document, types = types_from(restricted)
        self.assertNotIn("write-open", codes(validate_types(document, types)))

    def test_edge_rejects_query_tags(self):
        document, types = types_from(
            {"name": "T", "tagType": "UdtType", "tags": [{"name": "Q", "tagType": "AtomicTag", "valueSource": "db", "readOnly": True}]}
        )
        self.assertNotIn("edge-unsupported", codes(validate_types(document, types, "standard")))
        edge = validate_types(document, types, "edge")
        self.assertTrue(any(issue.code == "edge-unsupported" and issue.severity == BLOCKING for issue in edge))

    def test_history_on_dataset_is_an_error(self):
        document, types = types_from(
            {"name": "T", "tagType": "UdtType", "tags": [{"name": "D", "tagType": "AtomicTag", "dataType": "DataSet", "historyEnabled": True, "readOnly": True}]}
        )
        self.assertIn("history-unsupported", codes(validate_types(document, types)))


class SiteTest(unittest.TestCase):
    def setUp(self):
        self.document = load_document(EXAMPLE / "udts.json")
        self.types = index_types(self.document)
        self.site = load_site(EXAMPLE / "site.json")
        self.definitions = approved_definitions()

    def plan(self, site=None, definitions=None):
        return resolve_site(site or self.site, self.document, self.types, definitions or self.definitions)

    def test_parameter_precedence_records_the_source(self):
        plan = self.plan()
        params = plan.equipment[0].parameters
        self.assertEqual(params["opcDevice"].value, "SYN_UPS_A1")
        self.assertEqual(params["opcDevice"].source, "instance")
        self.assertEqual(params["opcServer"].source, "site")

    def test_approved_exact_match_has_no_errors(self):
        plan = self.plan()
        self.assertFalse(blocks_production(plan.issues), [issue.as_dict() for issue in plan.issues])
        self.assertEqual(plan.equipment[1].overrides[0]["value"], 110)

    def test_draft_library_blocks_production(self):
        plan = self.plan(definitions=load_library(LIBRARY))
        self.assertIn("not-production-match", codes(plan.issues))

    def test_instance_cannot_add_parameters(self):
        site = copy.deepcopy(self.site)
        site["equipment"][0]["parameters"]["Invented"] = "x"
        self.assertIn("parameter-undeclared", codes(self.plan(site).issues))

    def test_required_parameter_must_resolve(self):
        site = copy.deepcopy(self.site)
        del site["equipment"][0]["parameters"]["opcDevice"]
        self.assertIn("parameter-required", codes(self.plan(site).issues))

    def test_version_pin_must_match(self):
        site = copy.deepcopy(self.site)
        site["libraryVersions"]["electrical.ups.base"] = "2.0.0"
        self.assertIn("version-mismatch", codes(self.plan(site).issues))
        del site["libraryVersions"]["electrical.ups.base"]
        self.assertIn("version-unpinned", codes(self.plan(site).issues))

    def test_conflicting_overrides_are_detected_and_not_applied(self):
        site = copy.deepcopy(self.site)
        overrides = site["equipment"][1]["overrides"]
        overrides.append({**overrides[0], "value": 120, "approvedBy": "SYNTHETIC-CR-0002"})
        plan = self.plan(site)
        self.assertIn("override-conflict", codes(plan.issues))
        self.assertEqual(plan.equipment[1].overrides, [])

    def test_override_rules(self):
        for change, code in (
            ({"approvalStatus": "pending"}, "override-unapproved"),
            ({"original": 90}, "override-stale"),
            ({"member": "Nope"}, "override-member"),
            ({"property": "typeId"}, "override-protected"),
        ):
            site = copy.deepcopy(self.site)
            site["equipment"][1]["overrides"][0].update(change)
            plan = self.plan(site)
            self.assertIn(code, codes(plan.issues), change)
            self.assertEqual(plan.equipment[1].overrides, [], change)
        site = copy.deepcopy(self.site)
        del site["equipment"][1]["overrides"][0]["reason"]
        self.assertIn("override-fields", codes(self.plan(site).issues))

    def test_duplicate_equipment_id(self):
        site = copy.deepcopy(self.site)
        site["equipment"].append(copy.deepcopy(site["equipment"][0]))
        self.assertIn("equipment-duplicate", codes(self.plan(site).issues))

    def test_site_compare(self):
        other = copy.deepcopy(self.site)
        other["siteId"] = "SYN-02"
        other["equipment"][0]["parameters"]["opcDevice"] = "SYN_UPS_B1"
        other["equipment"][1]["overrides"] = []
        other["equipment"].append({"id": "UPS_B9", "definitionId": "electrical.ups.base", "udtType": "UPS/UPS_Standard", "parameters": {"opcDevice": "X"}})
        report = compare_sites(self.plan(), self.plan(other))
        self.assertEqual(report["onlyRight"], ["UPS_B9"])
        self.assertEqual(report["differentParameters"], [{"id": "UPS_A1", "parameter": "opcDevice", "left": "SYN_UPS_A1", "right": "SYN_UPS_B1"}])
        self.assertEqual([item["id"] for item in report["differentOverrides"]], ["UPS_A2"])


class InstanceTest(unittest.TestCase):
    def test_generates_each_instance_with_overrides_only_where_set(self):
        document = load_document(EXAMPLE / "udts.json")
        plan = resolve_site(load_site(EXAMPLE / "site.json"), document, index_types(document), approved_definitions())
        tags = instance_document(plan)["tags"]
        ups_folder = tags[0]["tags"][0]
        self.assertEqual([tags[0]["name"], ups_folder["name"]], ["Electrical", "UPS"])
        first, second = ups_folder["tags"]
        self.assertEqual(first["typeId"], "UPS/UPS_Standard")
        self.assertEqual(first["parameters"]["opcDevice"], {"dataType": "String", "value": "SYN_UPS_A1"})
        self.assertNotIn("tags", first)
        self.assertEqual(second["tags"], [{"name": "LoadPercent", "tagType": "AtomicTag", "engHigh": 110}])


class SimulationTest(unittest.TestCase):
    def setUp(self):
        self.definition = load_library(LIBRARY)[0]
        self.scenario = load_scenario(EXAMPLE / "scenario-comm-loss.json")

    def test_comm_loss_and_stale_scenario_passes(self):
        result = run_scenario(self.scenario, self.definition)
        failed = [item for item in result["assertions"] if not item["passed"]]
        self.assertEqual(failed, [])
        self.assertIn("not received", result["trace"][3]["note"])
        self.assertIn("Simulated", result["label"])

    def test_is_deterministic(self):
        self.assertEqual(run_scenario(self.scenario, self.definition), run_scenario(copy.deepcopy(self.scenario), self.definition))

    def test_wrong_expectation_fails(self):
        scenario = copy.deepcopy(self.scenario)
        scenario["expect"] = [{"step": 2, "state": "normal"}]
        self.assertFalse(run_scenario(scenario, self.definition)["passed"])

    def test_rejects_bad_input(self):
        for change in ({"initial": {"input_voltage": 480.0}}, {"steps": [{"event": "set", "point": "load_percent", "value": "high"}]}, {"steps": [{"event": "explode"}]}):
            scenario = {**copy.deepcopy(self.scenario), **change}
            with self.assertRaises(ValueError):
                run_scenario(scenario, self.definition)


class FaceplateTest(unittest.TestCase):
    def setUp(self):
        self.definition = load_library(LIBRARY)[0]
        self.contract = load_faceplates(FACEPLATES)["faceplate.ups.standard"]
        document = load_document(EXAMPLE / "udts.json")
        self.udt = effective_node(index_types(document), "UPS/UPS_Standard")

    def test_library_faceplate_matches_contract_and_udt(self):
        self.assertEqual(check_faceplate(self.contract, self.definition, self.udt), [])

    def test_faceplate_rules(self):
        raw = {"schemaVersion": "1.0", "id": "faceplate.ups.standard", "version": "0", "equipmentType": "ups", "approvalStatus": "draft", "pathParameter": "udtPath", "reads": ["input_voltage", "made_up"], "writes": ["load_percent"]}
        issues = check_faceplate(faceplate_from_dict(raw), self.definition, self.udt)
        self.assertIn("faceplate-writes", codes(issues))
        self.assertIn("faceplate-point", codes(issues))
        udt = copy.deepcopy(self.udt)
        udt.children = [child for child in udt.children if child.name != "LoadPercent"]
        self.assertIn("faceplate-member", codes(check_faceplate(self.contract, self.definition, udt)))

    def test_preview_follows_simulated_quality(self):
        result = run_scenario(load_scenario(EXAMPLE / "scenario-comm-loss.json"), self.definition)
        view = preview(self.contract, self.definition, result["trace"][2])
        self.assertEqual(view["equipmentState"], "communication_failure")
        self.assertEqual({row["quality"] for row in view["rows"]}, {"Bad_NotConnected"})
        self.assertEqual(view["perspectiveExport"]["status"], "blocked")


class PackageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.document = load_document(EXAMPLE / "udts.json")
        self.types = index_types(self.document)
        self.site = load_site(EXAMPLE / "site.json")
        self.site["synthetic"] = False
        self.plan = resolve_site(self.site, self.document, self.types, approved_definitions())

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, folder, plan=None, site=None):
        return build_package(self.out / folder, plan or self.plan, site or self.site, self.document, self.types, created_at="2026-12-03T00:00:00Z")

    def test_deterministic_package_and_clean_verify(self):
        first = self.build("a")
        second = self.build("b")
        self.assertEqual(first["packageId"], second["packageId"])
        for name in ("udts.json", "tags.json", "site.json", "validation.json", "manifest.json"):
            self.assertEqual((self.out / "a" / name).read_bytes(), (self.out / "b" / name).read_bytes(), name)
        self.assertTrue(first["productionReady"])
        self.assertEqual(first["gatewayVerification"]["status"], "blocked")
        self.assertTrue(all(step["status"] == "blocked" for step in first["installSteps"]))
        self.assertTrue(verify_package(self.out / "a")["ok"])

    def test_detects_modified_missing_and_extra_files(self):
        self.build("p")
        folder = self.out / "p"
        tags = folder / "tags.json"
        tags.write_bytes(tags.read_bytes().replace(b"SYN_UPS_A1", b"SYN_UPS_ZZ"))
        (folder / "notes.txt").write_text("added", encoding="utf-8")
        (folder / "site.json").unlink()
        problems = " ".join(verify_package(folder)["problems"])
        self.assertIn("tags.json was modified", problems)
        self.assertIn("site.json is missing", problems)
        self.assertIn("notes.txt is not in the manifest", problems)

    def test_failed_validation_blocks_release(self):
        site = copy.deepcopy(self.site)
        site["target"] = "moon"
        plan = resolve_site(site, self.document, self.types, approved_definitions())
        with self.assertRaises(PackageRefused):
            self.build("x", plan, site)
        self.assertFalse((self.out / "x").exists())
        draft = resolve_site(self.site, self.document, self.types, load_library(LIBRARY))
        self.assertFalse(self.build("d", draft)["productionReady"])

    def test_secret_values_are_refused(self):
        site = copy.deepcopy(self.site)
        site["database"] = {"password": "hunter2-not-real"}
        with self.assertRaises(PackageRefused) as caught:
            self.build("s", site=site)
        self.assertNotIn("hunter2-not-real", str(caught.exception))
        self.assertFalse((self.out / "s").exists())

    def test_synthetic_site_is_never_production_ready(self):
        site = load_site(EXAMPLE / "site.json")
        plan = resolve_site(site, self.document, self.types, approved_definitions())
        manifest = self.build("syn", plan, site)
        self.assertFalse(manifest["productionReady"])
        self.assertIn("synthetic", manifest["knownLimitations"][0])


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli.main(list(args))
        return code, buffer.getvalue()

    def test_example_workflow_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self.run_cli("site", "check", str(EXAMPLE / "site.json"), "--udts", str(EXAMPLE / "udts.json"))
            self.assertEqual(code, 1)
            self.assertIn("not-production-match", out)
            folder = Path(tmp) / "pkg"
            code, out = self.run_cli("package", "build", str(EXAMPLE / "site.json"), "--udts", str(EXAMPLE / "udts.json"), "--out", str(folder))
            self.assertEqual(code, 1)
            self.assertFalse(json.loads(out)["productionReady"])
            code, out = self.run_cli("package", "verify", str(folder))
            self.assertEqual(code, 0)
            code, out = self.run_cli("simulate", str(EXAMPLE / "scenario-comm-loss.json"), "--faceplate")
            self.assertEqual(code, 0)
            self.assertIn("faceplatePreview", json.loads(out))


if __name__ == "__main__":
    unittest.main()
