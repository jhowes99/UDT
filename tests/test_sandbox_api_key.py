"""tools/sandbox_api_key.py on config files shaped like the sandbox's own. No gateway needed."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "sandbox_api_key.py"
spec = importlib.util.spec_from_file_location("sandbox_api_key", TOOL)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

ADMIN = {"name": "Authenticated", "children": [{"name": "Roles", "children": [{"name": "Administrator", "children": []}]}]}
LEVELS = {"securityLevels": [{"name": "Authenticated", "description": "Represents a user who has been authenticated by the system.", "children": [{"name": "Roles", "children": [{"name": "Administrator", "children": []}]}]}]}
PROPERTIES = {"readPermissions": {"type": "AnyOf", "securityLevels": [ADMIN]}, "writePermissions": {"type": "AnyOf", "securityLevels": [ADMIN]}, "allowUserAdmin": True}
KEY = {"profile": {"secureChannelRequired": False, "securityLevels": [], "type": "basic-token"}, "settings": {"tokenHash": "not-a-real-hash"}}


class SandboxApiKeyTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name) / "data" / "config" / "resources" / "core" / "ignition"
        for name, value in (("security-levels", LEVELS), ("security-properties", PROPERTIES), ("api-token/new-key", KEY)):
            (self.root / name).mkdir(parents=True)
            (self.root / name / "config.json").write_text(json.dumps(value), encoding="utf-8")

    def tearDown(self):
        self.dir.cleanup()

    def read(self, name):
        return json.loads((self.root / name / "config.json").read_text(encoding="utf-8"))

    def test_dry_run_writes_nothing(self):
        report = tool.run(self.root, None, apply=False)
        self.assertIn("API key: new-key", report)
        self.assertTrue(any(line.startswith("Dry run") for line in report))
        self.assertEqual(self.read("security-levels"), LEVELS)
        self.assertEqual(self.read("api-token/new-key"), KEY)

    def test_apply_adds_and_keeps_everything_else(self):
        tool.run(self.root, None, apply=True)
        levels = self.read("security-levels")["securityLevels"][0]["children"]
        self.assertEqual([child["name"] for child in levels], ["Roles", "StudioApi"])
        properties = self.read("security-properties")
        self.assertTrue(properties["allowUserAdmin"])
        for name in ("readPermissions", "writePermissions"):
            self.assertEqual(properties[name]["securityLevels"], [ADMIN, tool.GRANT])
        key = self.read("api-token/new-key")
        self.assertEqual(key["settings"], KEY["settings"])
        self.assertEqual(key["profile"]["securityLevels"][0]["children"][0]["name"], "StudioApi")
        self.assertEqual(tool.run(self.root, None, apply=True)[-1], "Nothing to change.")

    def test_never_prints_the_key(self):
        report = "\n".join(tool.run(self.root, None, apply=True))
        self.assertNotIn("not-a-real-hash", report)

    def test_refuses_other_folders_and_unclear_keys(self):
        with self.assertRaises(ValueError):
            tool.run(Path(self.dir.name), None, apply=False)
        (self.root / "api-token" / "second").mkdir()
        (self.root / "api-token" / "second" / "config.json").write_text(json.dumps(KEY), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Name one with --key"):
            tool.run(self.root, None, apply=False)
        with self.assertRaisesRegex(ValueError, "No API key named"):
            tool.run(self.root, "missing", apply=False)
        self.assertIn("API key: second", tool.run(self.root, "second", apply=False))


if __name__ == "__main__":
    unittest.main()
