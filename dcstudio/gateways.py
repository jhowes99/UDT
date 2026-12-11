"""The shared Dev and QA gateways, besides the sandbox on this PC. Off until a person sets them up.

A named gateway is used only when both are true:

- its address is set in .env (DEV_GATEWAY_URL, QA_GATEWAY_URL; compose passes them to Forge
  as FORGE_DEV_URL and FORGE_QA_URL; the older DCSTUDIO_ names still work), as
  http(s)://<private IPv4 address>:<port>;
- its API token is in sandbox/secrets/<name>-gateway-api-token (ignored by git).

A host name is refused, so company DNS cannot point Forge somewhere else, and so is a public
or loopback address. Nothing here contacts a gateway: it only says which URLs the gateway client
may use and which token goes with each.
"""

from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit

from dcstudio.settings import setting

ROOT = Path(__file__).resolve().parents[1]
SECRETS = ROOT / "sandbox" / "secrets"
NAMED = (("dev", "Dev gateway"), ("qa", "QA gateway"))
REFUSED_PORTS = {9088}  # the p6-* containers; never ours


@dataclass(frozen=True)
class NamedGateway:
    name: str
    label: str
    url: str
    token_file: Path
    problem: str = ""

    @property
    def host(self) -> str:
        return urlsplit(self.url).hostname or ""

    @property
    def ready(self) -> bool:
        return not self.problem and self.token_file.exists()

    def as_dict(self) -> dict[str, object]:
        state = "refused" if self.problem else "ready" if self.ready else "no token"
        return {"name": self.name, "label": self.label, "url": self.url, "state": state, "problem": self.problem,
                "tokenFile": str(self.token_file.relative_to(ROOT)) if self.token_file.is_relative_to(ROOT) else str(self.token_file)}


def check_url(url: str) -> str:
    """Why a named gateway's URL is refused, or "" when it is acceptable."""

    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        return "Use http:// or https://."
    try:
        address = ipaddress.ip_address(parts.hostname or "")
    except ValueError:
        return "Use the gateway's IP address, not a host name."
    if address.version != 4 or not address.is_private or address.is_loopback or address.is_link_local:
        return "Only a private IPv4 address on the company network is allowed (10.x, 172.16-31.x, 192.168.x)."
    try:
        port = parts.port
    except ValueError:
        return "The port is not a number."
    if port in REFUSED_PORTS:
        return f"Port {port} is refused."
    if parts.path not in {"", "/"} or parts.query or parts.username:
        return "Give only scheme, address and port, for example http://10.0.0.5:8088."
    return ""


def configured(env: Mapping[str, str] | None = None, secrets: Path = SECRETS) -> list[NamedGateway]:
    """The named gateways whose address is set, ready or not."""

    env = os.environ if env is None else env
    found = []
    for name, label in NAMED:
        url = setting(f"{name.upper()}_URL", "", env).strip().rstrip("/")
        if url:
            found.append(NamedGateway(name, label, url, secrets / f"{name}-gateway-api-token", check_url(url)))
    return found


def ready_hosts(env: Mapping[str, str] | None = None, secrets: Path = SECRETS) -> set[str]:
    return {gateway.host for gateway in configured(env, secrets) if gateway.ready}


def lookup(url: str, env: Mapping[str, str] | None = None, secrets: Path = SECRETS) -> NamedGateway | None:
    """The named gateway a URL points at (same scheme, address and port), if any."""

    def key(text: str) -> tuple[str, str, int | None]:
        parts = urlsplit(text)
        try:
            port = parts.port
        except ValueError:
            port = -1
        return parts.scheme, parts.hostname or "", port or (443 if parts.scheme == "https" else 80)

    target = key(url.rstrip("/"))
    return next((gateway for gateway in configured(env, secrets) if key(gateway.url) == target), None)
