import tempfile
import unittest
from pathlib import Path

from dcstudio.graph import (
    GENERIC_SCHEMA,
    GraphError,
    GraphStore,
    apply_op,
    blank,
    compare_graphs,
    from_document,
    generate_instances,
    instantiate,
    to_csv,
    validate,
)


def equipment(graph, node_id, **properties):
    props = {"name": node_id, **properties}
    return apply_op(graph, {"op": "add-node", "id": node_id, "type": "equipment", "x": 10, "y": 10, "properties": props})


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = GraphStore(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_nodes_and_relationships_can_be_edited_and_undone(self):
        self.store.create("plant")
        self.store.apply("plant", {"op": "add-node", "id": "site", "type": "site", "properties": {"name": "North"}})
        self.store.apply("plant", {"op": "add-node", "id": "ups", "type": "equipment", "properties": {"name": "UPS 1", "udtType": "DataCenter/Electrical/UPS/UPS"}})
        self.store.apply("plant", {"op": "add-relationship", "id": "link", "type": "contains", "source": "site", "target": "ups"})
        edited = self.store.apply("plant", {"op": "update-node", "id": "ups", "properties": {"tagPath": "[default]UPS1", "faceplate": "Faceplates/UPS"}})
        self.assertEqual(edited["nodes"][1]["properties"]["tagPath"], "[default]UPS1")
        self.store.apply("plant", {"op": "update-relationship", "id": "link", "properties": {"note": "explicit"}})
        self.store.apply("plant", {"op": "delete-relationship", "id": "link"})
        self.assertEqual(self.store.load("plant")["relationships"], [])
        self.store.undo("plant")
        self.assertEqual(self.store.load("plant")["relationships"][0]["id"], "link")
        self.store.redo("plant")
        self.assertEqual(self.store.load("plant")["relationships"], [])
        self.store.apply("plant", {"op": "delete-node", "id": "ups"})
        self.assertEqual([node["id"] for node in self.store.load("plant")["nodes"]], ["site"])

    def test_validation_reports_real_problems_and_allows_a_generic_cycle(self):
        graph = blank("g")
        graph = equipment(graph, "ups", name="")
        graph["relationships"].append({"id": "bad", "type": "contains", "source": "ups", "target": "missing", "properties": {}})
        findings = {item["id"] for item in validate(graph, {"DataCenter/Electrical/UPS/UPS"})}
        self.assertIn("graph:required-property:ups.name", findings)
        self.assertIn("graph:missing-endpoint:bad", findings)
        cycle = blank("cycle")
        cycle = equipment(cycle, "a")
        cycle = equipment(cycle, "b")
        cycle = apply_op(cycle, {"op": "add-relationship", "id": "ab", "type": "connects", "source": "a", "target": "b"})
        cycle = apply_op(cycle, {"op": "add-relationship", "id": "ba", "type": "connects", "source": "b", "target": "a"})
        self.assertFalse(any(item["id"].startswith("graph:prohibited-cycle") for item in validate(cycle)))
        prohibited = dict(cycle)
        prohibited["schema"] = {**GENERIC_SCHEMA, "prohibitedCycles": ["connects"]}
        self.assertTrue(any(item["status"] == "failed" and "cycle" in item["id"] for item in validate(prohibited)))

    def test_duplicate_ids_and_bad_types_are_rejected(self):
        graph = equipment(blank("g"), "ups")
        with self.assertRaises(GraphError):
            equipment(graph, "ups")
        with self.assertRaises(GraphError):
            apply_op(graph, {"op": "add-node", "id": "x", "type": "transformer", "properties": {"name": "T"}})
        with self.assertRaises(GraphError):
            apply_op(graph, {"op": "add-relationship", "id": "nope", "type": "feeds", "source": "ups", "target": "ups"})

    def test_import_keeps_unknown_properties_and_survives_a_new_store(self):
        graph = equipment(blank("kept"), "ups", vendorCode="synthetic")
        imported = self.store.import_graph(graph)
        self.assertEqual(imported["nodes"][0]["properties"]["vendorCode"], "synthetic")
        reopened = GraphStore(Path(self.tmp.name)).load("kept")
        self.assertEqual(reopened["nodes"][0]["properties"]["vendorCode"], "synthetic")
        exported = from_document(reopened)
        self.assertEqual(exported["nodes"][0]["properties"]["vendorCode"], "synthetic")
        tables = to_csv(exported)
        self.assertIn("ups", tables["nodes"])

    def test_template_clone_and_baseline_protection(self):
        self.store.create("base", "baseline")
        with self.assertRaises(GraphError):
            self.store.apply("base", {"op": "add-node", "id": "site", "type": "site", "properties": {"name": "A"}})
        cloned = self.store.clone("base", "candidate")
        self.store.instantiate("candidate", "generic.site-equipment", "row")
        self.assertEqual(self.store.load("base")["nodes"], [])
        candidate = self.store.load("candidate")
        self.assertTrue(any(node["id"] == "row-equipment" for node in candidate["nodes"]))
        self.assertTrue(candidate["provenance"]["templateSynthetic"])
        again = instantiate(blank("other"), "generic.site-equipment", "row")
        compared = compare_graphs(self.store.load("base"), again)
        self.assertTrue(any(item["kind"] == "node-added" for item in compared["changes"]))

    def test_generation_requires_an_explicit_udt_and_does_not_use_the_name(self):
        graph = equipment(blank("gen"), "ups")
        generated = generate_instances(graph, {"DataCenter/Electrical/UPS/UPS"})
        self.assertEqual(generated["document"]["tags"], [])
        self.assertIn("No explicit udtType", generated["skipped"][0]["reason"])
        named = apply_op(graph, {"op": "update-node", "id": "ups", "properties": {"udtType": "DataCenter/Electrical/UPS/UPS", "instanceName": "UPS-A", "parameters": {"DeviceName": "UPS-A"}}})
        generated = generate_instances(named, {"DataCenter/Electrical/UPS/UPS"})
        self.assertEqual(generated["document"]["tags"][0]["typeId"], "DataCenter/Electrical/UPS/UPS")
        self.assertEqual(generated["document"]["tags"][0]["parameters"]["DeviceName"], "UPS-A")
        missing = generate_instances(named, set())
        self.assertEqual(missing["document"]["tags"], [])
        self.assertIn("not in the open document", missing["skipped"][0]["reason"])

    def test_a_known_defect_is_detected_and_a_fix_clears_it(self):
        broken = equipment(blank("g"), "ups", name="")
        self.assertTrue(any(item["status"] == "failed" for item in validate(broken)))
        fixed = apply_op(broken, {"op": "update-node", "id": "ups", "properties": {"name": "UPS 1"}})
        self.assertFalse(any(item["id"] == "graph:required-property:ups.name" for item in validate(fixed)))
