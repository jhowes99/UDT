"""The Dev and QA gateways: off until set up, private addresses only, their own tokens. No network."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dcstudio import gateways, server  # noqa: E402
from dcstudio.gateway import GatewayError, SandboxGateway  # noqa: E402

DEV = "http://10.20.30.40:8088"
QA = "https://10.20.30.41:8043"


class GatewaysTest(unittest.TestCase):
    def setUp(self) -> None:
        self.secrets = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.secrets, ignore_errors=True)
        self.env = {"DCSTUDIO_DEV_URL": DEV, "DCSTUDIO_QA_URL": QA}

    def token(self, name: str) -> None:
        (self.secrets / f"{name}-gateway-api-token").write_text("t-" + name, encoding="utf-8")

    def test_nothing_is_set_up_by_default(self) -> None:
        self.assertEqual(gateways.configured({}, self.secrets), [])

    def test_an_address_without_a_token_is_not_ready(self) -> None:
        found = {g.name: g for g in gateways.configured(self.env, self.secrets)}
        self.assertEqual(set(found), {"dev", "qa"})
        self.assertFalse(found["dev"].ready)
        self.assertEqual(found["dev"].as_dict()["state"], "no token")
        self.token("dev")
        self.assertTrue(gateways.lookup(DEV + "/", self.env, self.secrets).ready)
        self.assertFalse(gateways.lookup(QA, self.env, self.secrets).ready)

    def test_only_private_ip_addresses(self) -> None:
        for url in ("http://gateway.example.com:8088", "http://8.8.8.8:8088", "http://127.0.0.1:8088",
                    "http://169.254.1.1:8088", "ftp://10.0.0.1", "http://10.0.0.1:9088", "http://10.0.0.1:8088/web"):
            self.assertTrue(gateways.check_url(url), url)
        for url in (DEV, QA, "http://192.168.1.5:8088", "http://172.16.0.9"):
            self.assertEqual(gateways.check_url(url), "", url)

    def test_a_refused_address_is_never_ready(self) -> None:
        self.token("dev")
        named = gateways.configured({"DCSTUDIO_DEV_URL": "http://gw.example.com:8088"}, self.secrets)[0]
        self.assertTrue(named.problem)
        self.assertFalse(named.ready)

    def test_lookup_matches_scheme_address_and_port(self) -> None:
        self.assertIsNotNone(gateways.lookup("http://10.20.30.40:8088", self.env, self.secrets))
        self.assertIsNone(gateways.lookup("http://10.20.30.40:8089", self.env, self.secrets))
        self.assertIsNone(gateways.lookup("https://10.20.30.40:8088", self.env, self.secrets))


class ClientTest(unittest.TestCase):
    def setUp(self) -> None:
        self.secrets = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.secrets, ignore_errors=True)
        env = {"DCSTUDIO_DEV_URL": DEV}
        real = gateways.configured
        patcher = mock.patch.object(gateways, "configured", lambda e=None, s=None: real(env, self.secrets))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_client_refuses_dev_until_its_token_exists(self) -> None:
        with self.assertRaises(GatewayError):
            SandboxGateway(DEV, "x")
        (self.secrets / "dev-gateway-api-token").write_text("dev-token", encoding="utf-8")
        self.assertEqual(SandboxGateway(DEV, "x").name, "dev")
        with self.assertRaises(GatewayError):
            SandboxGateway("http://10.20.30.99:8088", "x")
        self.assertEqual(SandboxGateway("http://127.0.0.1:18088", "x").name, "sandbox")

    def test_each_gateway_uses_its_own_token(self) -> None:
        (self.secrets / "dev-gateway-api-token").write_text("dev-token\n", encoding="utf-8")
        sandbox_token = self.secrets / "sandbox-token"
        sandbox_token.write_text("sandbox-token", encoding="utf-8")
        self.assertEqual(server.sandbox_gateway(DEV, sandbox_token)._token, "dev-token")
        self.assertEqual(server.sandbox_gateway("http://127.0.0.1:18088", sandbox_token)._token, "sandbox-token")


if __name__ == "__main__":
    unittest.main()
