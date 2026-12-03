"""Read-only Central adapter interface and a mock.

No Central API contract has been supplied, so there is no live adapter. The
mock reads synthetic fixture files and says so in every record it returns.
Write-back is refused by every adapter until it is explicitly approved, and
nothing in this repository approves it.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

RECORD_FIELDS = ("id", "resourceType", "version", "schemaVersion", "approvalStatus", "payload")
SUPPORTED_SCHEMAS = frozenset({"1.0"})

LIVE_ADAPTER_STATUS = {
    "status": "blocked",
    "reason": "No approved Central API contract: endpoints, authentication, and payload formats are not documented here.",
}


class CentralError(Exception):
    pass


class TransientCentralError(CentralError):
    """Timeout, rate limit, or server error. Safe to retry."""


class AuthExpiredError(CentralError):
    """Credentials expired. Not retried: a person must sign in again."""


class WriteBackDisabled(CentralError):
    pass


@dataclass
class Page:
    records: list[dict[str, Any]]
    next_token: str | None


class CentralAdapter(Protocol):
    source_system: str

    def capabilities(self) -> dict[str, Any]: ...

    def list_records(self, resource_type: str, page_token: str | None, page_size: int) -> Page: ...

    def write_back(self, record: dict[str, Any]) -> None: ...


def checksum(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def check_record(record: Any) -> list[str]:
    if not isinstance(record, dict):
        return ["Record is not an object."]
    problems = [f"Missing {key}." for key in RECORD_FIELDS if key not in record]
    if "schemaVersion" in record and str(record["schemaVersion"]) not in SUPPORTED_SCHEMAS:
        problems.append(f"Schema version {record['schemaVersion']!r} is not supported.")
    if "id" in record and not str(record["id"]).strip():
        problems.append("Record id is blank.")
    return problems


class MockCentralAdapter:
    """Serves fixture files. Every record is marked as coming from the mock."""

    source_system = "central-mock"

    def __init__(self, fixture_dir: Path, failures: list[Exception] | None = None):
        self.fixture_dir = fixture_dir
        self.failures = list(failures or [])
        self.calls = 0

    def capabilities(self) -> dict[str, Any]:
        return {
            "sourceSystem": self.source_system,
            "mock": True,
            "readOnly": True,
            "writeBack": False,
            "resourceTypes": sorted(path.stem for path in self.fixture_dir.glob("*.json")),
            "liveAdapter": dict(LIVE_ADAPTER_STATUS),
        }

    def list_records(self, resource_type: str, page_token: str | None, page_size: int) -> Page:
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)
        path = self.fixture_dir / f"{resource_type}.json"
        if not path.is_file():
            raise CentralError(f"The mock has no {resource_type} fixture.")
        records = json.loads(path.read_text(encoding="utf-8"))
        start = int(page_token or 0)
        chunk = records[start : start + page_size]
        end = start + len(chunk)
        return Page([{**item, "mock": True} for item in chunk], str(end) if end < len(records) else None)

    def write_back(self, record: dict[str, Any]) -> None:
        raise WriteBackDisabled("Central write-back is disabled. It needs explicit approval and an approved API contract.")


@dataclass
class RetryPolicy:
    attempts: int = 3
    base_delay: float = 0.5
    sleep: Callable[[float], None] = field(default=lambda seconds: None)

    def run(self, operation: Callable[[], Any], audit: list[dict[str, Any]], what: str) -> Any:
        for attempt in range(1, self.attempts + 1):
            try:
                result = operation()
                audit.append({"operation": what, "attempt": attempt, "outcome": "ok"})
                return result
            except TransientCentralError as exc:
                audit.append({"operation": what, "attempt": attempt, "outcome": "transient", "detail": str(exc)})
                if attempt == self.attempts:
                    raise
                self.sleep(self.base_delay * 2 ** (attempt - 1))
            except CentralError as exc:
                audit.append({"operation": what, "attempt": attempt, "outcome": "failed", "detail": type(exc).__name__})
                raise
        raise CentralError("Retry policy ran no attempts.")


@dataclass
class PullResult:
    records: list[dict[str, Any]]
    rejected: list[dict[str, Any]]
    audit: list[dict[str, Any]]


def pull(adapter: CentralAdapter, resource_type: str, policy: RetryPolicy | None = None, page_size: int = 50) -> PullResult:
    policy = policy or RetryPolicy()
    audit: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    token: str | None = None
    while True:
        page = policy.run(lambda: adapter.list_records(resource_type, token, page_size), audit, f"list {resource_type} page {token or 0}")
        for record in page.records:
            problems = check_record(record)
            if problems:
                rejected.append({"id": record.get("id") if isinstance(record, dict) else None, "problems": problems})
            else:
                records.append(record)
        if page.next_token is None:
            break
        token = page.next_token
    return PullResult(records, rejected, audit)
