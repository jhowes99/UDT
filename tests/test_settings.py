import unittest

from dcstudio import gateways
from dcstudio.settings import setting


class SettingTests(unittest.TestCase):
    def test_forge_name_wins(self):
        env = {"FORGE_SANDBOX_URL": "http://gateway:8088", "DCSTUDIO_SANDBOX_URL": "http://old:8088"}
        self.assertEqual(setting("SANDBOX_URL", "x", env), "http://gateway:8088")

    def test_old_name_still_works(self):
        self.assertEqual(setting("HOST", "127.0.0.1", {"DCSTUDIO_HOST": "0.0.0.0"}), "0.0.0.0")

    def test_blank_counts_as_not_set(self):
        env = {"FORGE_OCR_COMMAND": " ", "DCSTUDIO_OCR_COMMAND": "python ocr.py"}
        self.assertEqual(setting("OCR_COMMAND", "", env), "python ocr.py")
        self.assertEqual(setting("OCR_COMMAND", "none", {}), "none")

    def test_named_gateways_read_either_name(self):
        for key in ("FORGE_DEV_URL", "DCSTUDIO_DEV_URL"):
            found = gateways.configured({key: "http://10.1.2.3:8088"})
            self.assertEqual([(g.name, g.url) for g in found], [("dev", "http://10.1.2.3:8088")])


if __name__ == "__main__":
    unittest.main()
