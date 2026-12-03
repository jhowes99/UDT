import json
import unittest
from pathlib import Path

from dcstudio.equipment import definition_from_dict, load_library
from dcstudio.ignition import (
    export_node,
    index_types,
    inheritance_cycles,
    load_document,
    members_of,
    missing_type_refs,
    parse_node,
    semantic_equal,
)
from dcstudio.match import (
    EXACT,
    EXTENSION,
    INHERITED,
    INSUFFICIENT,
    MAPPING,
    PARAMETERIZATION,
    match_type,
)


ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "library" / "equipment"
EXAMPLE = (
    ROOT.parent
    / "Meta-TypeF-udt-generator-main"
    / "Meta-TypeF-udt-generator-main"
    / "cache"
    / "07-MES-04-01"
    / "udts.json"
)


def udt(name, type_id="", parameters=None, tags=None, **extra):
    node = {
        "name": name,
        "tagType": "UdtType",
        "typeId": type_id,
        "parameters": parameters
        or {
            "opcServer": {"dataType": "String", "value": "Ignition OPC UA Server"},
            "opcDevice": {"dataType": "String", "value": "UPS1"},
        },
        "tags": tags
        if tags is not None
        else [
            {
                "name": "InputVoltage",
                "tagType": "AtomicTag",
                "dataType": "Float4",
                "valueSource": "opc",
                "opcItemPath": "ns=1;s=[{opcDevice}]InputVoltage",
            },
            {
                "name": "LoadPercent",
                "tagType": "AtomicTag",
                "dataType": "Float4",
                "valueSource": "opc",
                "opcItemPath": "ns=1;s=[{opcDevice}]LoadPercent",
            },
        ],
    }
    node.update(extra)
    return node


class RoundTripTest(unittest.TestCase):
    def test_unknown_property_and_expression_survive(self):
        original = parse_node(
            {
                "name": "_types_",
                "tagType": "Folder",
                "tags": [
                    udt(
                        "UPS_Standard",
                        vendorNote="keep me",
                        tags=[
                            {
                                "name": "InputVoltage",
                                "tagType": "AtomicTag",
                                "dataType": "Float4",
                                "valueSource": "expr",
                                "expression": "{opcDevice}",
                                "futureField": {"kept": True},
                            }
                        ],
                    )
                ],
            }
        )
        exported = parse_node(export_node(original))
        self.assertTrue(semantic_equal(original, exported))
        member = exported.children[0].children[0]
        self.assertEqual(member.props["expression"], "{opcDevice}")
        self.assertEqual(member.props["futureField"], {"kept": True})
        self.assertEqual(exported.children[0].props["vendorNote"], "keep me")

    def test_cycle_is_reported_once(self):
        document = parse_node(
            {
                "name": "_types_",
                "tagType": "Folder",
                "tags": [
                    {"name": "A", "tagType": "UdtType", "typeId": "B", "tags": []},
                    {"name": "B", "tagType": "UdtType", "typeId": "A", "tags": []},
                ],
            }
        )
        cycles = inheritance_cycles(index_types(document))
        self.assertEqual(len(cycles), 1)
        self.assertIn("A", cycles[0])
        self.assertIn("B", cycles[0])

    def test_missing_instance_type_is_listed(self):
        document = parse_node(
            {
                "name": "_types_",
                "tagType": "Folder",
                "tags": [
                    {
                        "name": "Parent",
                        "tagType": "UdtType",
                        "typeId": "",
                        "tags": [
                            {"name": "Child", "tagType": "UdtInstance", "typeId": "Missing/Type"}
                        ],
                    }
                ],
            }
        )
        types = index_types(document)
        self.assertEqual(missing_type_refs(document, types), ["Missing/Type"])


class MatchTest(unittest.TestCase):
    def setUp(self):
        self.definitions = load_library(LIBRARY)
        raw = json.loads((LIBRARY / "electrical.ups.base.json").read_text(encoding="utf-8"))
        for mapping in raw["approvedMappings"]:
            mapping["verified"] = True
        self.verified_draft = [definition_from_dict(raw, source="verified copy")]
        raw["approvalStatus"] = "approved"
        self.approved = [definition_from_dict(raw, source="approved copy")]

    def test_library_file_loads(self):
        self.assertEqual(self.definitions[0].id, "electrical.ups.base")
        self.assertEqual(self.definitions[0].approval_status, "draft")

    def test_unverified_library_mapping_is_not_exact(self):
        result = match_type("UPS/UPS_Standard", parse_node(udt("UPS_Standard")), self.definitions)
        self.assertEqual(result.classification, MAPPING)
        self.assertFalse(result.production_export_allowed)

    def test_missing_data_type_means_int4(self):
        node = parse_node(
            udt(
                "UPS_Standard",
                tags=[
                    {"name": "InputVoltage", "tagType": "AtomicTag", "valueSource": "opc",
                     "opcItemPath": "ns=1;s=[{opcDevice}]InputVoltage"},
                ],
            )
        )
        self.assertEqual(members_of(node)[0].data_type, "Int4")
        self.assertEqual(members_of(parse_node(udt("X", tags=[{"name": "M", "tagType": "AtomicTag"}])))[0].value_source, "memory")

    def test_exact_structure_stays_draft_blocked(self):
        result = match_type("UPS/UPS_Standard", parse_node(udt("UPS_Standard")), self.verified_draft)
        self.assertEqual(result.classification, EXACT)
        self.assertFalse(result.production_export_allowed)
        self.assertTrue(any("draft" in reason for reason in result.reasons))

    def test_exact_and_approved_can_export(self):
        result = match_type("UPS/UPS_Standard", parse_node(udt("UPS_Standard")), self.approved)
        self.assertEqual(result.classification, EXACT)
        self.assertTrue(result.production_export_allowed)

    def test_name_alone_is_not_a_match(self):
        node = parse_node(
            udt(
                "UPS_Base",
                tags=[
                    {
                        "name": "FDM",
                        "tagType": "Folder",
                        "tags": [
                            {"name": "DC", "tagType": "AtomicTag", "dataType": "String", "valueSource": "memory"}
                        ],
                    }
                ],
            )
        )
        result = match_type("UPS/Base/UPS_Base", node, self.definitions)
        self.assertEqual(result.classification, INSUFFICIENT)
        self.assertFalse(result.production_export_allowed)
        self.assertTrue(any("was not used as evidence" in reason for reason in result.reasons))
        self.assertTrue(any("InputVoltage" in reason for reason in result.reasons))

    def test_unverified_opc_path_stays_unresolved(self):
        node = parse_node(
            udt(
                "UPS_Standard",
                tags=[
                    {
                        "name": "InputVoltage",
                        "tagType": "AtomicTag",
                        "dataType": "Float4",
                        "valueSource": "opc",
                        "opcItemPath": "ns=9;s=Guess",
                    },
                    {
                        "name": "LoadPercent",
                        "tagType": "AtomicTag",
                        "dataType": "Float4",
                        "valueSource": "opc",
                        "opcItemPath": "ns=1;s=[{opcDevice}]LoadPercent",
                    },
                ],
            )
        )
        result = match_type("UPS/UPS_Standard", node, self.approved)
        self.assertEqual(result.classification, MAPPING)
        self.assertFalse(result.production_export_allowed)
        self.assertTrue(any("was not invented" in reason or "unresolved" in reason for reason in result.reasons))

    def test_missing_opc_path_is_not_invented(self):
        node = parse_node(
            udt(
                "UPS_Standard",
                tags=[
                    {"name": "InputVoltage", "tagType": "AtomicTag", "dataType": "Float4", "valueSource": "opc"},
                    {
                        "name": "LoadPercent",
                        "tagType": "AtomicTag",
                        "dataType": "Float4",
                        "valueSource": "opc",
                        "opcItemPath": "ns=1;s=[{opcDevice}]LoadPercent",
                    },
                ],
            )
        )
        result = match_type("UPS/UPS_Standard", node, self.approved)
        self.assertEqual(result.classification, MAPPING)
        self.assertTrue(any("not invented" in reason for reason in result.reasons))

    def test_parameter_default_difference(self):
        node = parse_node(
            udt(
                "UPS_Standard",
                parameters={
                    "opcServer": {"dataType": "String", "value": "Other Server"},
                    "opcDevice": {"dataType": "String", "value": "UPS1"},
                },
            )
        )
        result = match_type("UPS/UPS_Standard", node, self.approved)
        self.assertEqual(result.classification, PARAMETERIZATION)

    def test_approved_extension(self):
        tags = udt("UPS_Standard")["tags"] + [
            {"name": "Faceplate Priority", "tagType": "AtomicTag", "dataType": "DataSet", "valueSource": "memory"}
        ]
        result = match_type("UPS/UPS_Standard", parse_node(udt("UPS_Standard", tags=tags)), self.approved)
        self.assertEqual(result.classification, EXTENSION)

    def test_unexpected_member_needs_a_new_inherited_definition(self):
        tags = udt("UPS_Standard")["tags"] + [
            {"name": "VendorScratch", "tagType": "AtomicTag", "dataType": "String", "valueSource": "memory"}
        ]
        result = match_type("UPS/UPS_Standard", parse_node(udt("UPS_Standard", tags=tags)), self.approved)
        self.assertEqual(result.classification, INHERITED)

    def test_data_type_conflict_is_insufficient(self):
        node = parse_node(
            udt(
                "UPS_Standard",
                tags=[
                    {
                        "name": "InputVoltage",
                        "tagType": "AtomicTag",
                        "dataType": "Int4",
                        "opcItemPath": "ns=1;s=[{opcDevice}]InputVoltage",
                    },
                    {
                        "name": "LoadPercent",
                        "tagType": "AtomicTag",
                        "dataType": "Float4",
                        "opcItemPath": "ns=1;s=[{opcDevice}]LoadPercent",
                    },
                ],
            )
        )
        result = match_type("UPS/UPS_Standard", node, self.approved)
        self.assertEqual(result.classification, INSUFFICIENT)
        self.assertTrue(any("data type" in reason for reason in result.reasons))

    def test_equipment_parent_cycle_is_rejected(self):
        raw = json.loads((LIBRARY / "electrical.ups.base.json").read_text(encoding="utf-8"))
        raw["id"] = "electrical.ups.child"
        raw["parentId"] = "electrical.ups.base"
        child = definition_from_dict(raw, source="child")
        parent = self.definitions[0]
        parent.parent_id = child.id
        with self.assertRaises(ValueError):
            from dcstudio.equipment import _reject_parent_cycles

            _reject_parent_cycles([parent, child])


class ExampleBlockTest(unittest.TestCase):
    def test_example_ups_is_imported_and_not_called_a_match(self):
        if not EXAMPLE.exists():
            self.skipTest("example UDT export is not on this machine")
        document = load_document(EXAMPLE)
        types = index_types(document)
        self.assertIn("UPS/Base/UPS_Base", types)
        self.assertEqual(types["UPS/Profile/UPS_KW_UPS"].type_id, "UPS/Base/UPS_Base")
        self.assertEqual(types["UPS/Device/UPS_KW_UPS_Device"].type_id, "UPS/Profile/UPS_KW_UPS")
        self.assertEqual(inheritance_cycles(types), [])
        self.assertTrue(semantic_equal(document, parse_node(export_node(document))))
        result = match_type("UPS/Base/UPS_Base", types["UPS/Base/UPS_Base"], load_library(LIBRARY))
        self.assertEqual(result.classification, INSUFFICIENT)
        self.assertFalse(result.production_export_allowed)
        self.assertIn("opcServer", types["UPS/Base/UPS_Base"].props["parameters"])


if __name__ == "__main__":
    unittest.main()
