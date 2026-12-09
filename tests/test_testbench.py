"""The test bench: its result store, its runner, the services view, and its routes. No gateway needed."""

import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from dcstudio.gateway import GatewayError
from dcstudio.ignition import index_types, load_document
from dcstudio.server import build_server
from dcstudio.testbench import LIBRARY, ResultStore, Runner, applicable, outcome, rows, services

ROOT = Path(__file__).resolve().parents[1]
UDTS = ROOT / "library" / "udts" / "datacenter-all.json"


class ApplicableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.types = index_types(load_document(UDTS))

    def test_checks_follow_the_protocol(self):
        self.assertEqual(applicable(self.types, "DataCenter/Electrical/UPS/UPS_Modbus"), ["build", "sim", "opcua", "faults"])
        bacnet = next(t for t in self.types if t.endswith("_BACnet"))
        self.assertEqual(applicable(self.types, bacnet), ["build", "sim", "opcua"])
        self.assertEqual(applicable(self.types, "DataCenter/Electrical/UPS/UPS_SNMP"), ["build"])
        self.assertEqual(applicable(self.types, LIBRARY), ["build", "faceplates"])

    def test_one_row_per_udt(self):
        found = rows(self.types)
        self.assertEqual(len(found), len(self.types))
        ups = next(r for r in found if r["id"] == "DataCenter/Electrical/UPS/UPS_Modbus")
        self.assertEqual((ups["name"], ups["folder"], ups["protocol"]), ("UPS_Modbus", "DataCenter/Electrical/UPS", "Modbus"))


class OutcomeTest(unittest.TestCase):
    def test_build_uses_the_sandbox_check_unless_a_studio_check_failed(self):
        checks = [{"id": "validation", "title": "Validation", "status": "pass", "summary": ""},
                  {"id": "sandbox", "title": "Sandbox", "status": "pass", "summary": "0 differences."}]
        self.assertEqual(outcome("build", {"checks": checks})[:2], ("pass", "0 differences."))
        checks[0]["status"] = "fail"
        status, summary, _ = outcome("build", {"checks": checks})
        self.assertEqual(status, "fail")
        self.assertIn("Validation", summary)
        checks[0]["status"], checks[1]["status"] = "pass", "skipped"
        self.assertEqual(outcome("build", {"checks": checks})[0], "skipped")

    def test_simulator_results_keep_their_points(self):
        status, summary, detail = outcome("sim", {"status": "pass", "summary": "3 of 3", "protocol": "Modbus", "points": [{"member": "A"}], "note": "x"})
        self.assertEqual((status, summary, detail["protocol"], len(detail["points"])), ("pass", "3 of 3", "Modbus", 1))
        self.assertNotIn("note", detail)
        self.assertEqual(outcome("faults", {"status": "fail", "scenarios": []})[2]["protocol"], "Modbus")
        self.assertEqual(outcome("sim", {"status": "weird"})[0], "fail")

    def test_faceplates_use_the_sandbox_result(self):
        status, _, detail = outcome("faceplates", {"views": ["a"], "sandbox": {"status": "pass", "summary": "1 of 1"}, "data": "zip"})
        self.assertEqual(status, "pass")
        self.assertNotIn("data", detail)


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = ResultStore(Path(self.dir.name) / "testbench")

    def tearDown(self):
        self.dir.cleanup()

    def test_latest_knows_the_result_before_it(self):
        first = self.store.add({"target": "A", "check": "sim", "status": "pass", "summary": "ok"}, {"points": [1]})
        second = self.store.add({"target": "A", "check": "sim", "status": "fail", "summary": "bad"}, {"points": [2]})
        self.store.add({"target": "B", "check": "sim", "status": "pass", "summary": "ok"}, {})
        self.assertLess(first["id"], second["id"])
        cell = self.store.latest()["A"]["sim"]
        self.assertEqual((cell["status"], cell["previous"], cell["runs"]), ("fail", "pass", 2))
        self.assertEqual([h["status"] for h in self.store.history("A", "sim")], ["fail", "pass"])
        self.assertEqual(self.store.run(first["id"])["detail"], {"points": [1]})

    def test_a_broken_line_is_skipped_and_ids_are_checked(self):
        self.store.add({"target": "A", "check": "sim", "status": "pass", "summary": ""}, {})
        with self.store.lines.open("a", encoding="utf-8") as out:
            out.write('{"target": "A", "check"\n')
        self.assertEqual(len(self.store.all()), 1)
        self.assertIsNone(self.store.run("../../secrets"))
        self.assertIsNone(self.store.run("20260101-000000-000"))


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = ResultStore(Path(self.dir.name))

    def tearDown(self):
        self.dir.cleanup()

    def test_runs_each_job_once_and_keeps_going_after_an_error(self):
        ran = []

        def sim(target):
            ran.append(target)
            if target == "B":
                raise RuntimeError("boom")
            return {"status": "pass", "summary": f"{target} ok", "protocol": "Modbus", "points": []}

        runner = Runner(self.store, {"sim": sim}, lambda: {"source": "lib.json"})
        status = runner.submit([("A", "sim"), ("B", "sim"), ("A", "sim"), ("C", "sim")])
        self.assertEqual(status["total"], 3)
        runner.wait()
        self.assertEqual(ran, ["A", "B", "C"])
        latest = self.store.latest()
        self.assertEqual(latest["B"]["sim"]["status"], "error")
        self.assertIn("boom", latest["B"]["sim"]["summary"])
        self.assertEqual((latest["A"]["sim"]["source"], latest["A"]["sim"]["protocol"]), ("lib.json", "Modbus"))
        self.assertEqual((runner.status()["done"], runner.status()["failed"], runner.busy), (3, 1, False))

    def test_stop_empties_the_queue_but_lets_the_running_check_finish(self):
        started, release = threading.Event(), threading.Event()

        def slow(target):
            started.set()
            release.wait(5)
            return {"status": "pass", "summary": ""}

        runner = Runner(self.store, {"sim": slow})
        runner.submit([("A", "sim"), ("B", "sim")])
        started.wait(5)
        self.assertTrue(runner.busy)
        self.assertEqual(runner.status()["running"]["target"], "A")
        stopped = runner.stop()
        self.assertEqual(stopped["queued"], [])
        release.set()
        runner.wait()
        self.assertEqual(list(self.store.latest()), ["A"])

    def test_unknown_check_is_refused(self):
        with self.assertRaises(ValueError):
            Runner(self.store, {}).submit([("A", "nope")])


class FakeGateway:
    def __init__(self, healthy=True, missing=False):
        self.healthy, self.missing = healthy, missing

    def status(self):
        return "RUNNING"

    def trial(self):
        return {"licenseMode": "Trial", "trialSecondsLeft": 600, "expired": False}

    def resources(self, resource):
        if self.missing:
            return []
        names = ["StudioVerifySim", "StudioVerifyBacnet"] if resource.endswith("/device") else ["StudioVerifyOpcUa"]
        return [{"name": n, "enabled": True, "healthchecks": {"status": {"result": {"healthy": self.healthy, "message": "Connected" if self.healthy else "Disconnected"}}}} for n in names]


class ServicesTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.sim = Path(self.dir.name) / "sim"
        self.sim.mkdir()
        self.store = ResultStore(Path(self.dir.name) / "bench")

    def tearDown(self):
        self.dir.cleanup()

    def test_health_comes_from_the_sandbox_and_files_from_work_sim(self):
        (self.sim / "modbus-registers.json").write_text(json.dumps({"holdingRegisters": {"0": 1, "1": 2}, "coils": {"0": True}, "units": {"2": {"holdingRegisters": {"0": 3}}}}), encoding="utf-8")
        (self.sim / "modbus-faults.json").write_text(json.dumps({"default": {"mode": "normal"}, "units": {"2": {"mode": "exception"}}}), encoding="utf-8")
        self.store.add({"target": "X/UPS_Modbus", "check": "sim", "status": "pass", "summary": "", "startedAt": "2026-12-09T10:00:00+00:00", "protocol": "Modbus"}, {})
        found = services(FakeGateway(), "", self.sim, self.store)
        self.assertEqual(found["gateway"]["state"], "RUNNING")
        modbus = next(s for s in found["simulators"] if s["id"] == "modbus")
        self.assertEqual((modbus["health"]["state"], modbus["serving"]["points"]), ("healthy", 4))
        self.assertEqual(modbus["faults"], {"mode": "normal", "units": {"2": "exception"}})
        self.assertEqual(modbus["lastUsedBy"]["target"], "X/UPS_Modbus")
        bacnet = next(s for s in found["simulators"] if s["id"] == "bacnet")
        self.assertEqual((bacnet["serving"]["points"], bacnet["lastUsedBy"]), (0, None))

    def test_unhealthy_missing_and_unreachable(self):
        self.assertEqual({s["health"]["state"] for s in services(FakeGateway(healthy=False), "", self.sim, self.store)["simulators"]}, {"unhealthy"})
        self.assertEqual({s["health"]["state"] for s in services(FakeGateway(missing=True), "", self.sim, self.store)["simulators"]}, {"not set up"})
        down = services(None, "No API token.", self.sim, self.store)
        self.assertEqual((down["gateway"]["state"], down["gateway"]["problem"]), ("unreachable", "No API token."))
        self.assertEqual({s["health"]["state"] for s in down["simulators"]}, {"unknown"})


def no_sandbox(url):
    raise GatewayError("No sandbox in the unit tests.")


class RouteTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        folder = Path(self.dir.name)
        self.server, self.ws = build_server(UDTS, folder / "out.json", 0, gateway_for=no_sandbox, builds_dir=folder / "builds")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.dir.cleanup()

    def request(self, path, body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": "application/json"} if body is not None else {})
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read())

    def wait_idle(self):
        for _ in range(200):
            if not self.request("/api/v1/testbench")["runner"]["running"] and not self.request("/api/v1/testbench")["runner"]["queued"]:
                return
            time.sleep(0.1)
        self.fail("the test bench did not finish")

    def test_page_and_a_build_run_without_a_sandbox(self):
        with urllib.request.urlopen(self.base + "/test.html") as response:
            self.assertIn(b"Test bench", response.read())
        bench = self.request("/api/v1/testbench")
        self.assertEqual(len(bench["rows"]), 74)
        self.assertIn("production-ready", bench["note"])
        target = "DataCenter/Electrical/UPS/UPS_SNMP"
        queued = self.request("/api/v1/testbench/run", {"jobs": [{"target": target, "check": "build"}, {"target": target, "check": "sim"}]})
        self.assertEqual(queued["total"], 1)  # sim does not apply to an SNMP UDT
        self.wait_idle()
        cell = self.request("/api/v1/testbench")["latest"][target]["build"]
        self.assertEqual(cell["status"], "skipped")
        self.assertIn("Sandbox not checked", cell["summary"])
        history = self.request("/api/v1/testbench/history?target=" + urllib.request.quote(target, safe="") + "&check=build")["history"]
        run = self.request("/api/v1/testbench/run?id=" + history[0]["id"])
        self.assertEqual(run["detail"]["checks"][-1]["status"], "skipped")
        status = self.request("/api/v1/testbench/status")
        self.assertEqual(status["gateway"]["state"], "unreachable")

    def test_bad_jobs_are_refused(self):
        for body in ({"jobs": []}, {"jobs": [{"target": "No/Such", "check": "build"}]}, {"jobs": [{"target": "DataCenter/Electrical/UPS/UPS_SNMP", "check": "faults"}]}):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.request("/api/v1/testbench/run", body)
            self.assertEqual(caught.exception.code, 400)
            caught.exception.close()
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/v1/testbench/run?id=bad")
        caught.exception.close()


if __name__ == "__main__":
    unittest.main()
