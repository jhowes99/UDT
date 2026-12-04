import unittest
from pathlib import Path

from dcstudio.ignition import index_types, load_document
from dcstudio.mib import MibError, parse, suggest

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "udts" / "datacenter-all.json"
SNMP = "DataCenter/Electrical/UPS/UPS_SNMP"

# DEMONSTRATION MIB written for these tests. 32473 is the enterprise number RFC 5612 reserves for documentation.
DEMO_MIB = b"""
DEMO-UPS-MIB DEFINITIONS ::= BEGIN
IMPORTS
    MODULE-IDENTITY, OBJECT-TYPE, Integer32, enterprises FROM SNMPv2-SMI
    DisplayString FROM SNMPv2-TC;

demoUps MODULE-IDENTITY
    LAST-UPDATED "202612030000Z"
    ORGANIZATION "DEMONSTRATION ONLY -- not a real vendor"
    DESCRIPTION "Demonstration MIB. ::= inside a string must not confuse the parser."
    ::= { enterprises 32473 7 }

demoIdent OBJECT IDENTIFIER ::= { demoUps 1 }
demoInput OBJECT IDENTIFIER ::= { demoUps 2 }

demoIdentModel OBJECT-TYPE
    SYNTAX     DisplayString
    MAX-ACCESS read-only
    STATUS     current
    DESCRIPTION "The UPS model name."
    ::= { demoIdent 2 }

demoBatteryStatus OBJECT-TYPE   -- a comment with OBJECT-TYPE in it
    SYNTAX     INTEGER { normal(1), low(2) }
    MAX-ACCESS read-only
    STATUS     current
    DESCRIPTION "Battery status."
    ::= { demoIdent 3 }

demoInputTable OBJECT-TYPE
    SYNTAX     SEQUENCE OF DemoInputEntry
    MAX-ACCESS not-accessible
    STATUS     current
    DESCRIPTION "One row per input phase."
    ::= { demoInput 1 }

demoInputEntry OBJECT-TYPE
    SYNTAX     DemoInputEntry
    MAX-ACCESS not-accessible
    STATUS     current
    DESCRIPTION "A phase."
    INDEX      { demoInputIndex }
    ::= { demoInputTable 1 }

demoInputIndex OBJECT-TYPE
    SYNTAX     Integer32 (1..3)
    MAX-ACCESS not-accessible
    STATUS     current
    DESCRIPTION "Phase number."
    ::= { demoInputEntry 1 }

demoInputVoltage OBJECT-TYPE
    SYNTAX     Integer32
    UNITS      "0.1 Volts"
    MAX-ACCESS read-only
    STATUS     current
    DESCRIPTION "Input voltage of this phase."
    ::= { demoInputEntry 2 }

END
"""


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.result = parse([("DEMO-UPS-MIB.txt", DEMO_MIB)])
        self.objects = {o["name"]: o for o in self.result["objects"]}

    def test_resolves_oids_from_the_file(self):
        self.assertEqual(self.result["modules"][0]["module"], "DEMO-UPS-MIB")
        self.assertEqual(len(self.result["modules"][0]["sha256"]), 64)
        self.assertEqual(self.objects["demoIdentModel"]["oid"], "1.3.6.1.4.1.32473.7.1.2")
        self.assertEqual(self.objects["demoInputVoltage"]["oid"], "1.3.6.1.4.1.32473.7.2.1.1.2")
        self.assertEqual(self.result["unresolved"], [])

    def test_shapes_units_and_hidden_objects(self):
        self.assertEqual(self.objects["demoIdentModel"]["shape"], "scalar")
        self.assertEqual(self.objects["demoInputVoltage"]["shape"], "column")
        self.assertEqual(self.objects["demoInputVoltage"]["units"], "0.1 Volts")
        for hidden in ("demoInputTable", "demoInputEntry", "demoInputIndex"):
            self.assertNotIn(hidden, self.objects)

    def test_missing_parent_is_reported_not_guessed(self):
        orphan = DEMO_MIB.replace(b"{ enterprises 32473 7 }", b"{ demoVendorRoot 7 }")
        result = parse([("DEMO-UPS-MIB.txt", orphan)])
        self.assertEqual(result["objects"], [])
        self.assertEqual(result["unresolved"], ["demoVendorRoot"])

    def test_not_a_mib(self):
        with self.assertRaises(MibError):
            parse([("notes.txt", b"hello")])


class SuggestTests(unittest.TestCase):
    def setUp(self):
        self.types = index_types(load_document(LIBRARY))
        self.rows = {row["key"]: row for row in suggest(self.types, SNMP, parse([("DEMO-UPS-MIB.txt", DEMO_MIB)]))}

    def test_scalars_get_dot_zero_and_phases_get_their_row(self):
        self.assertEqual(self.rows["Oid_Info_Model"]["candidates"][0]["address"], "1.3.6.1.4.1.32473.7.1.2.0")
        for phase in "123":
            best = self.rows[f"Oid_Input_VoltageL{phase}"]["candidates"][0]
            self.assertEqual(best["address"], f"1.3.6.1.4.1.32473.7.2.1.1.2.{phase}")
            self.assertTrue(any("Units" in note for note in best["notes"]))

    def test_enumerated_object_for_a_boolean_is_flagged(self):
        on_battery = [c for c in self.rows["Oid_Status_OnBattery"]["candidates"] if c["name"] == "demoBatteryStatus"]
        self.assertTrue(on_battery and any("number code" in note for note in on_battery[0]["notes"]))

    def test_no_match_means_no_candidate(self):
        self.assertEqual(self.rows["Oid_Info_SerialNumber"]["candidates"], [])

    def test_type_without_oids(self):
        with self.assertRaises(MibError):
            suggest(self.types, "DataCenter/Electrical/UPS/UPS_Modbus", {"objects": []})


class CatalogTests(unittest.TestCase):
    def test_catalog_is_links_only(self):
        import json

        catalog = json.loads((ROOT / "library" / "oem" / "ups.sources.json").read_text(encoding="utf-8"))
        self.assertEqual(catalog["format"], "dcstudio-oem-sources/1")
        for vendor in catalog["vendors"]:
            for source in vendor["sources"]:
                self.assertTrue(source["url"].startswith("https://"), source)
                self.assertIn(source["kind"], ("mib", "modbus", "guide"))
                self.assertNotIn("register", source)


if __name__ == "__main__":
    unittest.main()
