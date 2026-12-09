"""The BACnet, OPC UA and Modbus-fault simulator proofs. No gateway needed."""

import contextlib
import importlib.util
import io
import json
import struct
import tempfile
import unittest
from pathlib import Path

from dcstudio.gateway import GatewayError
from dcstudio.ignition import index_types, load_document
from dcstudio.sim import (
    BACNET_DEVICE, BACNET_INSTANCE, BACNET_LOCAL, DEVICE, OPCUA_CONNECTION, SimError, _meets, ensure_bacnet_device, ensure_device,
    plan, plan_bacnet, plan_for, plan_opcua, protocol, read_faults, restart_device, test_tags, write_faults,
)

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-all.json"
TYPES = index_types(load_document(LIBRARY))
UPS = "DataCenter/Electrical/UPS/UPS_Modbus"
CRAH = "DataCenter/Mechanical/Cooling/CRAH_BACnet"


class ProtocolTests(unittest.TestCase):
    def test_each_udt_goes_to_the_simulator_for_its_protocol(self):
        self.assertEqual(protocol(TYPES, UPS), "Modbus")
        self.assertEqual(protocol(TYPES, CRAH), "BACnet")
        self.assertEqual(protocol(TYPES, "DataCenter/Electrical/UPS/UPS_SNMP"), "")
        self.assertEqual(protocol(TYPES, "No/Such/Type"), "")
        self.assertEqual(plan_for(TYPES, CRAH)["protocol"], "BACnet")

    def test_the_library_has_proofs_for_18_modbus_and_10_bacnet_udts(self):
        counts: dict[str, int] = {}
        for type_id in TYPES:
            kind = protocol(TYPES, type_id)
            counts[kind] = counts.get(kind, 0) + 1
        self.assertEqual(counts.get("Modbus"), 18)
        self.assertEqual(counts.get("BACnet"), 10)


class BacnetPlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = plan_bacnet(TYPES, CRAH)

    def test_numbers_and_booleans_become_value_objects_with_browsed_item_paths(self):
        objects = self.plan["objects"]["objects"]
        self.assertEqual(len({(o["type"], o["instance"]) for o in objects}), len(objects), "object identifiers repeat")
        for point in self.plan["points"]:
            if point["dataType"] == "Boolean":
                self.assertRegex(point["address"], r"^BinaryValue\d+\.Present_Value$")
            elif point["dataType"] != "String":
                self.assertRegex(point["address"], r"^AnalogValue\d+\.Present_Value$")
                exact = struct.unpack(">f", struct.pack(">f", point["expected"]))[0]
                self.assertEqual(exact, point["expected"], "Present_Value is a 32-bit REAL, so the value must be exact in it")

    def test_text_members_read_device_properties(self):
        text = {p["member"]: p for p in self.plan["points"] if p["dataType"] == "String"}
        self.assertEqual(text["Info/Model"]["address"], f"Device{BACNET_INSTANCE}.Model_Name")
        self.assertEqual(self.plan["objects"]["device"]["modelName"], text["Info/Model"]["expected"])
        self.assertTrue(self.plan["objects"]["demonstration"])

    def test_a_modbus_udt_is_not_planned_as_bacnet(self):
        with self.assertRaises(SimError):
            plan_bacnet(TYPES, UPS)


class UnitAndOpcUaPlanTests(unittest.TestCase):
    def test_a_second_unit_gets_prefixed_addresses_and_other_values(self):
        one, two = plan(TYPES, UPS), plan(TYPES, UPS, unit=2, variant=1)
        for a, b in zip(one["points"], two["points"]):
            self.assertEqual(b["address"], "2." + a["address"])
            self.assertNotEqual(a["expected"], b["expected"])

    def test_opcua_nodes_are_the_item_paths_and_the_server_is_switched(self):
        the_plan = plan_opcua(TYPES, CRAH)
        self.assertEqual(the_plan["parameters"], {"OPCServer": OPCUA_CONNECTION})
        ids = [node["id"] for node in the_plan["nodes"]["nodes"]]
        self.assertEqual(ids, [f"[{the_plan['device']}]{p['address']}" for p in the_plan["points"]])
        instance = test_tags(the_plan)["tags"][0]["tags"][0]["tags"][0]
        self.assertEqual(instance["parameters"]["OPCServer"]["value"], OPCUA_CONNECTION)

    def test_test_tags_hold_a_second_instance_and_watched_members(self):
        one, two = plan(TYPES, UPS), plan(TYPES, UPS, unit=2, variant=1)
        folder = test_tags(one, more=[("Device2", two)], watch=["CommOK"])["tags"][0]["tags"][0]["tags"]
        self.assertEqual([tag["name"] for tag in folder], ["Device", "Device2", "Report", "Clock"])
        self.assertIn("Device2/CommOK", folder[3]["eventScripts"][0]["script"])


class FaultTests(unittest.TestCase):
    def test_the_faults_file_round_trips_and_refuses_unknown_modes(self):
        with tempfile.TemporaryDirectory() as folder:
            sim_dir = Path(folder)
            self.assertEqual(read_faults(sim_dir)["default"], {"mode": "normal"})
            write_faults(sim_dir, "normal", {2: "exception"}, exception=2)
            self.assertEqual(read_faults(sim_dir)["units"]["2"], {"mode": "exception", "exception": 2})
            with self.assertRaises(SimError):
                write_faults(sim_dir, "explode")
            with self.assertRaises(SimError):
                write_faults(sim_dir, "exception", exception=0)

    def test_expected_states(self):
        good = {"points": 3, "good": 3, "bad": 0, "commOK": "true"}
        bad = {"points": 3, "good": 0, "bad": 3, "commOK": "false"}
        half = {"points": 3, "good": 1, "bad": 2, "commOK": "false"}
        self.assertTrue(_meets(good, "good") and _meets(bad, "bad") and _meets(half, "any"))
        self.assertFalse(_meets(half, "good") or _meets(half, "bad") or _meets(good, "bad"))
        self.assertFalse(_meets({**bad, "commOK": "true"}, "bad"), "CommOK must go false too")


class FakeGateway:
    """Answers the resource routes the simulator setup uses, and records every change."""

    def __init__(self, devices=(), local=()):
        self.devices, self.local, self.changes = list(devices), list(local), []

    def _request(self, method, path, query=None, body=None, content_type=""):
        if method != "GET":
            self.changes.append((method, path, json.loads(body)))
            return b"{}"
        if path.endswith("/names/com.inductiveautomation.opcua/device"):
            return json.dumps({"items": [{"name": n} for n in self.devices]}).encode()
        if "/names/" in path and "Bacnet" in path:
            return json.dumps({"items": [{"name": n} for n in self.local]}).encode()
        if "/type/" in path and "Bacnet" in path:
            return json.dumps({"defaultConfig": {"ipConnectivity": {"bindPort": 47808}}}).encode()
        if path.endswith("/type/com.inductiveautomation.opcua/device"):
            schema = {"type": "object", "properties": {"connectivity": {"type": "object", "properties": {"port": {"type": "number", "default": 1}}}}}
            points = [{"typeId": t, "addComponent": {"settingsSchema": schema}} for t in ("ModbusTcp", "com.inductiveautomation.BacnetIpDeviceType")]
            return json.dumps({"extensionPoints": points}).encode()
        if "/find/" in path:
            return json.dumps({"name": path.rsplit("/", 1)[-1], "signature": "s", "config": {"settings": {}}}).encode()
        raise AssertionError(path)


class GatewaySetupTests(unittest.TestCase):
    def test_existing_devices_are_left_alone(self):
        gateway = FakeGateway(devices=[DEVICE, BACNET_DEVICE], local=[BACNET_LOCAL])
        self.assertEqual(ensure_device(gateway), "exists")
        self.assertEqual(ensure_bacnet_device(gateway), "exists")
        self.assertEqual(gateway.changes, [])

    def test_bacnet_setup_creates_only_its_own_devices_and_polls(self):
        gateway = FakeGateway(devices=["OtherDevice"])
        ensure_bacnet_device(gateway)
        self.assertEqual([change[2][0]["name"] for change in gateway.changes], [BACNET_LOCAL, BACNET_DEVICE])
        self.assertTrue(all(method == "POST" for method, _, _ in gateway.changes))
        self.assertFalse(gateway.changes[1][2][0]["config"]["settings"]["cov"]["enabled"])

    def test_restart_refuses_any_other_device(self):
        gateway = FakeGateway()
        with self.assertRaises(GatewayError):
            restart_device(gateway, "OtherDevice", sleep=lambda seconds: None)
        restart_device(gateway, BACNET_DEVICE, sleep=lambda seconds: None)
        self.assertEqual([body[0]["enabled"] for _, _, body in gateway.changes], [False, True])


class ComposeTests(unittest.TestCase):
    def test_every_simulator_is_profile_gated_with_no_port_and_a_read_only_data_folder(self):
        blocks: dict[str, list[str]] = {}
        current = None
        for line in (ROOT / "sandbox" / "docker-compose.yml").read_text(encoding="utf-8").splitlines():
            if line.startswith("  ") and not line.startswith("   ") and line.strip().endswith(":"):
                current = line.strip()[:-1]
                blocks[current] = []
            elif not line.startswith(" "):
                current = None
            elif current:
                blocks[current].append(line.strip())
        sims = {name: lines for name, lines in blocks.items() if name.startswith("sim-")}
        self.assertEqual(sorted(sims), ["sim-bacnet", "sim-modbus", "sim-opcua"])
        for name, lines in sims.items():
            self.assertIn('profiles: ["sim"]', lines, name)
            self.assertNotIn("ports:", lines, f"{name} must not publish a port")
            self.assertIn("- ../work/sim:/data:ro", lines, name)


def _modbus_simulator():
    spec = importlib.util.spec_from_file_location("sim_modbus_server", ROOT / "sim" / "modbus" / "server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ModbusSimulatorTests(unittest.TestCase):
    def setUp(self):
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def test_each_unit_serves_its_own_registers(self):
        server = _modbus_simulator()
        with tempfile.TemporaryDirectory() as folder:
            server.REGISTERS = Path(folder) / "modbus-registers.json"
            server.REGISTERS.write_text(json.dumps({"format": server.FORMAT, "demonstration": True, "holdingRegisters": {"0": 7}, "units": {"2": {"holdingRegisters": {"0": 9}}}}))
            self.assertEqual(server.answer(3, struct.pack(">HH", 0, 1), unit=1), bytes([3, 2, 0, 7]))
            self.assertEqual(server.answer(3, struct.pack(">HH", 0, 1), unit=2), bytes([3, 2, 0, 9]))
            self.assertEqual(server.answer(6, struct.pack(">HH", 0, 1)), bytes([0x86, 1]), "writes are refused")

    def test_faults_apply_per_unit(self):
        server = _modbus_simulator()
        with tempfile.TemporaryDirectory() as folder:
            server.FAULTS = Path(folder) / "modbus-faults.json"
            server.FAULTS.write_text(json.dumps({"format": server.FAULT_FORMAT, "default": {"mode": "normal"}, "units": {"2": {"mode": "no-response"}}}))
            self.assertEqual(server.fault(2)["mode"], "no-response")
            self.assertEqual(server.fault(1)["mode"], "normal")


if __name__ == "__main__":
    unittest.main()
