"""Import a package into the sandbox gateway and compare what the gateway kept.

A gateway on this PC, or a Dev or QA gateway a person set up (dcstudio.gateways). Calls the Ignition 8.3 Gateway API with an
X-Ignition-API-Token header. A passing report proves the sandbox accepted
the package. It does not approve the package or make it production-ready.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode, urlsplit

from dcstudio import gateways
from dcstudio.package import MANIFEST, verify_package

FORMAT = "dcstudio-sandbox-verification/1"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
# Inside the Docker setup the studio reaches the sandbox by its compose service
# name. Only a container may use it: on a PC a short name like this could
# resolve through company DNS to some other machine.
COMPOSE_SANDBOX = "gateway"
IN_CONTAINER = Path("/.dockerenv").exists()


def allowed_host(host: str | None, in_container: bool = IN_CONTAINER) -> bool:
    return host in LOOPBACK or (in_container and host == COMPOSE_SANDBOX)
TYPES_FOLDER = "_types_"
NOTE = "Sandbox verification only. It does not approve the package, and it does not make it production-ready."


class GatewayError(Exception):
    pass


class SandboxGateway:
    def __init__(self, url: str, token: str, timeout: float = 30, opener: Callable[..., Any] = urllib.request.urlopen):
        host = urlsplit(url).hostname
        named = gateways.lookup(url)
        if not allowed_host(host) and not (named and named.ready):
            raise GatewayError(f"Refusing {url}. The gateway client talks only to a gateway on this machine, "
                               "or to a Dev or QA gateway set up in .env with its own API token.")
        self.name = named.name if named else "sandbox"
        self.url = url.rstrip("/")
        self._token = token
        self._timeout = timeout
        self._opener = opener

    def _request(self, method: str, path: str, query: dict[str, str] | None = None, body: bytes | None = None, content_type: str = "application/octet-stream") -> bytes:
        target = self.url + path + ("?" + urlencode(query) if query else "")
        request = urllib.request.Request(target, data=body, method=method)
        request.add_header("X-Ignition-API-Token", self._token)
        if body is not None:
            request.add_header("Content-Type", content_type)
        try:
            with self._opener(request, timeout=self._timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:500].decode("utf-8", "replace")
            raise GatewayError(f"{method} {path} returned HTTP {exc.code}. {detail}".strip()) from None
        except urllib.error.URLError as exc:
            raise GatewayError(f"{method} {path} failed: {exc.reason}") from None

    def status(self) -> str:
        body = json.loads(self._request("GET", "/StatusPing"))
        return str(body.get("state", "")) if isinstance(body, dict) else ""

    def renew_trial(self) -> str:
        """Start a new 2-hour trial when the sandbox's has run out. An expired trial stops device reads and scripts."""
        trial = json.loads(self._request("GET", "/data/api/v1/trial"))
        if trial.get("licenseMode") != "Trial" or not trial.get("expired"):
            return ""
        self._request("POST", "/data/api/v1/trial", body=b"{}", content_type="application/json")
        return " The sandbox trial had run out and was restarted."

    def trial(self) -> dict[str, Any]:
        """The license mode and, in trial mode, trialSecondsLeft and expired. Read only."""
        return json.loads(self._request("GET", "/data/api/v1/trial"))

    def resources(self, resource: str) -> list[dict[str, Any]]:
        """Every resource of one type, for example com.inductiveautomation.opcua/device, with its healthchecks. Read only."""
        body = json.loads(self._request("GET", f"/data/api/v1/resources/list/{resource}"))
        items = body.get("items", []) if isinstance(body, dict) else body
        return [item for item in items or [] if isinstance(item, dict)]

    def export_tags(self, provider: str) -> dict[str, Any]:
        return json.loads(self._request("GET", "/data/api/v1/tags/export", {"provider": provider, "type": "json"}))

    def providers(self) -> list[str]:
        body = json.loads(self._request("GET", "/data/api/v1/resources/names/ignition/tag-provider"))
        items = body.get("items", body) if isinstance(body, dict) else body
        return [str(item.get("name") if isinstance(item, dict) else item) for item in items or []]

    def import_tags(self, provider: str, data: bytes, collision_policy: str = "Abort") -> dict[str, Any]:
        query = {"provider": provider, "type": "json", "collisionPolicy": collision_policy}
        return json.loads(self._request("POST", "/data/api/v1/tags/import", query, data))

    def project_names(self) -> list[str]:
        body = json.loads(self._request("GET", "/data/api/v1/projects/names"))
        items = body.get("items", body) if isinstance(body, dict) else body
        return [str(item.get("name") if isinstance(item, dict) else item) for item in items or []]

    def create_project(self, name: str, title: str, description: str) -> None:
        body = json.dumps({"name": name, "title": title, "description": description, "enabled": True}).encode("utf-8")
        self._request("POST", "/data/api/v1/projects", body=body, content_type="application/json")

    def export_project(self, name: str) -> bytes:
        return self._request("GET", f"/data/api/v1/projects/export/{name}")

    def import_project(self, name: str, archive: bytes, overwrite: bool = False) -> dict[str, Any]:
        query = {"overwrite": "true"} if overwrite else None
        answer = self._request("POST", f"/data/api/v1/projects/import/{name}", query, archive, "application/zip")
        return json.loads(answer) if answer.strip() else {}


def provider_is_empty(export: dict[str, Any]) -> bool:
    return all(child.get("name") == TYPES_FOLDER and not child.get("tags") for child in export.get("tags", []))


def _is_stub(node: dict[str, Any]) -> bool:
    """A placeholder the gateway lists for an inherited member, or a folder of only those."""
    return set(node) <= {"name", "tagType", "tags"} and all(_is_stub(child) for child in node.get("tags") or [])


def _compare(expected: dict[str, Any], actual: dict[str, Any], path: str, in_instance: bool, out: list[dict[str, Any]]) -> None:
    for key, value in expected.items():
        if key == "tags":
            continue
        if key not in actual:
            out.append({"path": f"{path}.{key}", "kind": "missing", "expected": value})
        elif actual[key] != value:
            out.append({"path": f"{path}.{key}", "kind": "changed", "expected": value, "actual": actual[key]})
    for key, value in actual.items():
        if key != "tags" and key not in expected:
            out.append({"path": f"{path}.{key}", "kind": "unexpected", "actual": value})

    scope = in_instance or expected.get("tagType") == "UdtInstance"
    wanted = {child["name"]: child for child in expected.get("tags", [])}
    found = {child["name"]: child for child in actual.get("tags", [])}
    for name, child in wanted.items():
        where = f"{path}/{name}" if path else name
        if name not in found:
            out.append({"path": where, "kind": "missing", "expected": child.get("tagType")})
        else:
            _compare(child, found[name], where, scope, out)
    for name, child in found.items():
        if name in wanted or (scope and _is_stub(child)):
            continue
        out.append({"path": f"{path}/{name}" if path else name, "kind": "unexpected", "actual": child.get("tagType")})


def compare_export(package_udts: dict[str, Any], package_tags: dict[str, Any], export: dict[str, Any]) -> list[dict[str, Any]]:
    """Differences between the package and a gateway export of the same provider.

    The gateway lists every member of an instance. Members the package does not
    override come back as bare name and tagType, and are not differences.
    """
    expected = {"tags": [package_udts, *package_tags.get("tags", [])]}
    differences: list[dict[str, Any]] = []
    _compare(expected, {"tags": export.get("tags", [])}, "", False, differences)
    return differences


def verify_in_sandbox(package_dir: Path, gateway: SandboxGateway, provider: str = "default", checked_at: str = "") -> dict[str, Any]:
    check = verify_package(package_dir)
    if not check["ok"]:
        raise GatewayError(f"Package failed verification: {check['problems']}")
    manifest = json.loads((package_dir / MANIFEST).read_text(encoding="utf-8"))

    state = gateway.status()
    if state != "RUNNING":
        raise GatewayError(f"Sandbox state is {state or 'unknown'}, not RUNNING.")
    if not provider_is_empty(gateway.export_tags(provider)):
        raise GatewayError(
            f"Sandbox provider [{provider}] is not empty. Reset it first with sandbox/Reset-SandboxTags.ps1. "
            "Abort skips existing tags one at a time, so leftovers would hide failures."
        )

    imports: list[dict[str, Any]] = []
    for name in ("udts.json", "tags.json"):
        result = gateway.import_tags(provider, (package_dir / name).read_bytes(), "Abort")
        imports.append(
            {
                "file": name,
                "collisionPolicy": "Abort",
                "successCount": result.get("successCount", 0),
                "failureCount": result.get("failureCount", 0),
                "failures": result.get("failures", []),
            }
        )
        if result.get("failureCount", 0):
            break

    failed = any(step["failureCount"] for step in imports)
    differences: list[dict[str, Any]] = []
    if not failed:
        package_udts = json.loads((package_dir / "udts.json").read_text(encoding="utf-8"))
        package_tags = json.loads((package_dir / "tags.json").read_text(encoding="utf-8"))
        differences = compare_export(package_udts, package_tags, gateway.export_tags(provider))

    return {
        "format": FORMAT,
        "packageId": manifest.get("packageId"),
        "siteId": manifest.get("siteId"),
        "synthetic": manifest.get("synthetic"),
        "checkedAt": checked_at,
        "gateway": {"url": gateway.url, "provider": provider, "scope": "sandbox"},
        "imports": imports,
        "differences": differences,
        "passed": not failed and not differences,
        "productionReady": manifest.get("productionReady", False),
        "note": NOTE,
    }
