"""Forge settings from the environment.

Forge was called UDT Studio, and its settings were named DCSTUDIO_<NAME>. Each setting is now
FORGE_<NAME>. The old name still works, so an existing .env, compose file or script keeps working;
when both are set, FORGE_<NAME> wins. The Python package stays `dcstudio` (see docs/MIGRATION.md).
"""

from __future__ import annotations

import os
from typing import Mapping

PREFIXES = ("FORGE_", "DCSTUDIO_")


def setting(name: str, default: str = "", env: Mapping[str, str] | None = None) -> str:
    """FORGE_<name>, else DCSTUDIO_<name>, else default. A blank value counts as not set."""

    env = os.environ if env is None else env
    for prefix in PREFIXES:
        value = env.get(prefix + name)
        if value is not None and value.strip():
            return value
    return default
