import copy
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dcstudio.cache import KEEP_SNAPSHOTS, Cache
from dcstudio.central import AuthExpiredError, MockCentralAdapter, RetryPolicy, TransientCentralError, WriteBackDisabled, pull
from dcstudio.equipment import definition_from_dict
from dcstudio.ignition import index_types, load_document
from dcstudio.package import build_package
from dcstudio.plan import check_plan, create_plan
from dcstudio.sites import load_site, resolve_site

ROOT = Path(__file__).resolve().parents[1]
MOCK = ROOT / "examples" / "central-mock"
EXAMPLE = ROOT / "examples" / "ups-synthetic"
LIBRARY = ROOT / "library" / "equipment"


def records():
    return [{**item, "mock": True} for item in json.loads((MOCK / "equipment.json").read_text(encoding="utf-8"))]


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


class CentralTest(unittest.TestCase):
    def test_pagination_and_mock_label(self):
        adapter = MockCentralAdapter(MOCK)
        result = pull(adapter, "equipment", page_size=2)
        self.assertEqual(adapter.calls, 2)
        self.assertEqual(len(result.records), 3)
        self.assertTrue(all(record["mock"] for record in result.records))
        self.assertTrue(adapter.capabilities()["mock"])
        self.assertEqual(adapter.capabilities()["liveAdapter"]["status"], "blocked")

    def test_transient_errors_are_retried_with_backoff(self):
        waits = []
        adapter = MockCentralAdapter(MOCK, failures=[TransientCentralError("timeout"), TransientCentralError("429")])
        result = pull(adapter, "equipment", RetryPolicy(attempts=3, base_delay=0.5, sleep=waits.append))
        self.assertEqual(len(result.records), 3)
        self.assertEqual(waits, [0.5, 1.0])
        self.assertEqual([entry["outcome"] for entry in result.audit], ["transient", "transient", "ok"])

    def test_expired_auth_is_not_retried(self):
        adapter = MockCentralAdapter(MOCK, failures=[AuthExpiredError("expired")])
        with self.assertRaises(AuthExpiredError):
            pull(adapter, "equipment")
        self.assertEqual(adapter.calls, 1)

    def test_write_back_is_refused(self):
        with self.assertRaises(WriteBackDisabled):
            MockCentralAdapter(MOCK).write_back(records()[0])

    def test_bad_records_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = records()
            bad[0]["schemaVersion"] = "9.9"
            del bad[1]["payload"]
            Path(tmp, "equipment.json").write_text(json.dumps(bad), encoding="utf-8")
            result = pull(MockCentralAdapter(Path(tmp)), "equipment")
        self.assertEqual(len(result.records), 1)
        self.assertEqual(len(result.rejected), 2)


class CacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "cache"
        self.clock = Clock()
        self.cache = Cache(self.folder, clock=self.clock)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_then_unchanged_then_update(self):
        self.assertEqual(len(self.cache.sync(records(), "central-mock")["added"]), 3)
        self.assertEqual(len(self.cache.sync(records(), "central-mock")["unchanged"]), 3)
        changed = records()
        changed[0]["version"] = "4"
        changed[0]["payload"] = {**changed[0]["payload"], "note": "changed"}
        self.assertEqual(self.cache.sync(changed, "central-mock")["updated"], ["equipment/SYN-01/UPS_A1"])

    def test_interrupted_sync_keeps_the_last_good_file(self):
        self.cache.sync(records(), "central-mock")
        before = (self.folder / "cache.json").read_bytes()
        changed = records()
        changed[0]["version"] = "9"

        def crash():
            raise KeyboardInterrupt("power loss")

        with self.assertRaises(KeyboardInterrupt):
            self.cache.sync(changed, "central-mock", before_replace=crash)
        self.assertEqual((self.folder / "cache.json").read_bytes(), before)
        reopened = Cache(self.folder, clock=self.clock)
        self.assertTrue(reopened.status()["recoveredInterruptedSync"])
        self.assertFalse((self.folder / "cache.json.tmp").exists())

    def test_local_change_is_kept_and_conflict_reported(self):
        self.cache.sync(records(), "central-mock")
        key = "equipment/SYN-01/UPS_A1"
        self.cache.set_local(key, {"note": "site edit"}, approved_by="SYN-CR-7", reason="Synthetic local change")
        self.assertEqual(self.cache.sync(records(), "central-mock")["keptLocal"], [key])
        moved = records()
        moved[0]["version"] = "4"
        self.assertEqual(self.cache.sync(moved, "central-mock")["conflicts"], [key])
        stored = self.cache.load()["records"][key]
        self.assertEqual(stored["payload"], {"note": "site edit"})
        self.assertEqual(stored["upstream"]["sourceVersion"], "4")
        self.assertIn("conflict", next(row for row in self.cache.status()["records"] if row["key"] == key)["flags"])
        self.cache.sync(moved, "central-mock", policy="take-remote")
        self.assertNotIn("localChange", self.cache.load()["records"][key])

    def test_local_change_needs_an_approver(self):
        self.cache.sync(records(), "central-mock")
        with self.assertRaises(ValueError):
            self.cache.set_local("equipment/SYN-01/UPS_A1", {}, approved_by="", reason="x")

    def test_full_refresh_marks_but_does_not_delete(self):
        self.cache.sync(records(), "central-mock")
        report = self.cache.sync(records()[:2], "central-mock", full=True)
        self.assertEqual(report["removedUpstream"], ["equipment/SYN-01/UPS_A3"])
        self.assertIn("equipment/SYN-01/UPS_A3", self.cache.load()["records"])

    def test_stale_and_integrity_flags(self):
        self.cache.sync(records(), "central-mock")
        self.clock.now += timedelta(days=8)
        self.assertTrue(all("stale" in row["flags"] for row in self.cache.status()["records"]))
        data = json.loads((self.folder / "cache.json").read_text(encoding="utf-8"))
        data["records"]["equipment/SYN-01/UPS_A2"]["payload"]["note"] = "tampered"
        (self.folder / "cache.json").write_text(json.dumps(data), encoding="utf-8")
        self.assertFalse(self.cache.status()["integrityOk"])

    def test_snapshots_are_limited_and_restorable(self):
        for version in range(1, 7):
            batch = records()
            batch[0]["version"] = str(version)
            self.cache.sync(batch, "central-mock")
        self.assertEqual(len(self.cache.status()["snapshots"]), KEEP_SNAPSHOTS)
        self.cache.restore_last_good()
        self.assertEqual(self.cache.load()["records"]["equipment/SYN-01/UPS_A1"]["sourceVersion"], "5")


class PlanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        raw = json.loads((LIBRARY / "electrical.ups.base.json").read_text(encoding="utf-8"))
        raw["approvalStatus"] = "approved"
        for mapping in raw["approvedMappings"]:
            mapping["verified"] = True
        self.definitions = [definition_from_dict(raw, source="approved test copy")]
        self.document = load_document(EXAMPLE / "udts.json")
        self.types = index_types(self.document)
        self.site = load_site(EXAMPLE / "site.json")
        self.site["synthetic"] = False
        self.package = self.root / "pkg"
        self.build(self.site, self.package)
        self.empty_udts = self.write("empty-udts.json", {"name": "_types_", "tagType": "Folder", "tags": []})
        self.empty_tags = self.write("empty-tags.json", {"tags": []})

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, site, folder):
        plan = resolve_site(site, self.document, self.types, self.definitions)
        return build_package(folder, plan, site, self.document, self.types)

    def write(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def changes(self, plan):
        return {(change["kind"], change["path"]): change["change"] for change in plan["changes"]}

    def test_empty_gateway_gets_creates_in_order(self):
        plan = create_plan(self.package, self.empty_udts, self.empty_tags)
        self.assertEqual(
            self.changes(plan),
            {("udt", "UPS/UPS_Standard"): "create", ("instance", "Electrical/UPS/UPS_A1"): "create", ("instance", "Electrical/UPS/UPS_A2"): "create"},
        )
        self.assertEqual(plan["order"][0], "udt UPS/UPS_Standard")
        self.assertTrue(all(change["verification"] == "unverified" for change in plan["changes"]))
        self.assertEqual(plan["blockedReasons"], [])
        self.assertEqual(plan["apply"]["status"], "blocked")

    def test_same_state_is_preserved(self):
        plan = create_plan(self.package, self.package / "udts.json", self.package / "tags.json")
        self.assertEqual(set(self.changes(plan).values()), {"preserve"})
        self.assertEqual(plan["requiredApprovals"], [])

    def test_update_conflict_and_remove_proposed(self):
        udts = json.loads((self.package / "udts.json").read_text(encoding="utf-8"))
        udts["tags"][0]["tags"][0]["tags"][1]["engHigh"] = 90
        tags = json.loads((self.package / "tags.json").read_text(encoding="utf-8"))
        ups = tags["tags"][0]["tags"][0]["tags"]
        ups[0]["typeId"] = "UPS/Other"
        ups.append({"name": "UPS_OLD", "tagType": "UdtInstance", "typeId": "UPS/UPS_Standard"})
        plan = create_plan(self.package, self.write("gw-udts.json", udts), self.write("gw-tags.json", tags))
        found = self.changes(plan)
        self.assertEqual(found[("udt", "UPS/UPS_Standard")], "update")
        self.assertEqual(found[("instance", "Electrical/UPS/UPS_A1")], "conflict")
        self.assertEqual(found[("instance", "Electrical/UPS/UPS_OLD")], "remove_proposed")
        self.assertEqual(len(plan["requiredApprovals"]), 3)
        self.assertTrue(plan["blockedReasons"])

    def test_approval_drift_and_tamper(self):
        plan = create_plan(self.package, self.empty_udts, self.empty_tags)
        approval = {"planId": plan["planId"], "approvedBy": "SYN-CAB-1"}
        self.assertTrue(check_plan(plan, self.empty_udts, self.empty_tags, approval)["approvable"])
        self.assertFalse(check_plan(plan, self.empty_udts, self.empty_tags, None)["approvable"])
        self.assertIn("different plan", " ".join(check_plan(plan, self.empty_udts, self.empty_tags, {"planId": "x", "approvedBy": "a"})["problems"]))
        drifted = self.write("empty-tags.json", {"tags": [{"name": "Surprise", "tagType": "Folder", "tags": []}]})
        self.assertIn("Drift", " ".join(check_plan(plan, self.empty_udts, drifted, approval)["problems"]))
        self.write("empty-tags.json", {"tags": []})
        edited = copy.deepcopy(plan)
        edited["changes"] = []
        self.assertIn("edited after", " ".join(check_plan(edited, self.empty_udts, self.empty_tags, approval)["problems"]))

    def test_modified_or_synthetic_package_is_blocked(self):
        tags = self.package / "tags.json"
        tags.write_text(tags.read_text(encoding="utf-8").replace("SYN_UPS_A1", "SYN_UPS_ZZ"), encoding="utf-8")
        plan = create_plan(self.package, self.empty_udts, self.empty_tags)
        self.assertIn("integrity", " ".join(plan["blockedReasons"]))
        synthetic = self.root / "syn"
        self.build(load_site(EXAMPLE / "site.json"), synthetic)
        self.assertIn("not production ready", " ".join(create_plan(synthetic, self.empty_udts, self.empty_tags)["blockedReasons"]))


if __name__ == "__main__":
    unittest.main()
