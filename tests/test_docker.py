import unittest
from pathlib import Path
from unittest import mock

from dcstudio import extract, gateway, server
from dcstudio.gateway import GatewayError, SandboxGateway, allowed_host

ROOT = Path(__file__).resolve().parents[1]


class SandboxHostTests(unittest.TestCase):
    def test_loopback_always_allowed(self):
        for host in ("127.0.0.1", "localhost", "::1"):
            self.assertTrue(allowed_host(host, in_container=False))

    def test_compose_name_only_inside_a_container(self):
        self.assertFalse(allowed_host("gateway", in_container=False))
        self.assertTrue(allowed_host("gateway", in_container=True))
        self.assertFalse(allowed_host("prod-gateway.example.com", in_container=True))

    def test_client_refuses_other_hosts(self):
        with self.assertRaises(GatewayError):
            SandboxGateway("http://10.1.2.3:8088", "token")


class StudioBindTests(unittest.TestCase):
    def test_studio_refuses_open_address_outside_a_container(self):
        with mock.patch.object(server, "IN_CONTAINER", False):
            with self.assertRaises(ValueError):
                server.build_server(ROOT / "examples" / "ups-synthetic" / "udts.json", ROOT / "work" / "never.json", 0, host="0.0.0.0")


class OcrCommandTests(unittest.TestCase):
    def test_local_ocr_command_replaces_docker_run(self):
        seen = {}

        def runner(command, **kwargs):
            seen["command"] = command
            return mock.Mock(returncode=0, stdout=b'{"pages": [{"page": 1, "text": "x"}]}', stderr=b"")

        with mock.patch.dict("os.environ", {"DCSTUDIO_OCR_COMMAND": "python /opt/dcstudio-ocr/extract.py"}):
            extract.read_document(b"data", runner=runner)
        self.assertEqual(seen["command"], ["python", "/opt/dcstudio-ocr/extract.py"])


class ComposeTests(unittest.TestCase):
    def test_every_published_port_is_loopback(self):
        for name in ("compose.yaml", "sandbox/docker-compose.yml"):
            for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
                text = line.strip().strip('"').lstrip("- ").strip('"')
                if text.count(":") >= 2 and text.split(":")[-1].isdigit() and "/" not in text:
                    self.assertTrue(text.startswith("127.0.0.1:"), f"{name}: {line}")


if __name__ == "__main__":
    unittest.main()
