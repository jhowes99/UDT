"""The test bench: run the sandbox checks for every UDT in the background, and keep every result.

One worker thread runs one check at a time, because every check shares the
sandbox gateway and the simulators' files. Each result is appended to
work/testbench/results.jsonl, and its full detail (every point, every fault
scenario) is kept in work/testbench/runs/<id>.json. Nothing here approves a
definition or signs off an address: a pass says the sandbox behaved, nothing more.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from dcstudio.gateway import GatewayError, SandboxGateway
from dcstudio.ignition import IgnitionNode
from dcstudio.sim import BACNET_DEVICE, DEVICE, DEVICES, OPC_CONNECTIONS, OPCUA_CONNECTION, protocol

FORMAT = "dcstudio-testbench/1"
LIBRARY = ""  # the target of the whole-library checks
NOTE = "Sandbox and DEMONSTRATION data only. A pass says the sandbox behaved. It approves nothing, signs off no address, and makes nothing production-ready."

# Checks on one UDT, in column order.
CHECKS = [
    {"id": "build", "label": "Verify & build", "what": "The studio's checks, then the UDT is imported into the sandbox and read back with no differences. Each run also writes an evidence package."},
    {"id": "sim", "label": "Simulator", "what": "Every address parameter reads Good with the expected DEMONSTRATION value from sim-modbus or sim-bacnet, whichever speaks the UDT's protocol."},
    {"id": "opcua", "label": "Through OPC UA", "what": "The same points, served by sim-opcua and read through the sandbox's OPC UA connection, with OPCServer switched on the test instance."},
    {"id": "faults", "label": "Modbus faults", "what": "Five fault scenarios on unit 0 and unit 2 (exception, no answer, slow answers, dropped connection). Each must be noticed, then recover."},
]
# Checks on the whole library.
LIBRARY_CHECKS = [
    {"id": "build", "label": "Verify & build, whole library", "what": "Every UDT at once: the studio's checks, then import into the sandbox and read back with no differences."},
    {"id": "faceplates", "label": "Faceplates", "what": "One read-only Perspective view per equipment class, imported into the sandbox project and read back unchanged."},
]
CHECK_IDS = {c["id"] for c in CHECKS} | {c["id"] for c in LIBRARY_CHECKS}
RUN_ID = re.compile(r"\d{8}-\d{6}-\d{3}")

# Each simulator, the studio's own gateway resource that talks to it, and the file it serves.
SIMULATORS = [
    {"id": "modbus", "label": "sim-modbus", "protocol": "Modbus", "speaks": "Modbus TCP", "resource": DEVICES, "name": DEVICE, "file": "modbus-registers.json"},
    {"id": "bacnet", "label": "sim-bacnet", "protocol": "BACnet", "speaks": "BACnet/IP", "resource": DEVICES, "name": BACNET_DEVICE, "file": "bacnet-objects.json"},
    {"id": "opcua", "label": "sim-opcua", "protocol": "OPC UA", "speaks": "OPC UA", "resource": OPC_CONNECTIONS, "name": OPCUA_CONNECTION, "file": "opcua-nodes.json"},
]


def _points(sim_id: str, data: dict[str, Any]) -> int:
    if sim_id == "modbus":
        tables = ("coils", "discreteInputs", "holdingRegisters", "inputRegisters")
        units = [data] + [u for u in (data.get("units") or {}).values() if isinstance(u, dict)]
        return sum(len(u.get(t) or {}) for u in units for t in tables)
    return len(data.get("objects" if sim_id == "bacnet" else "nodes") or [])


def _served(sim_dir: Path, sim_id: str, name: str) -> dict[str, Any]:
    path = sim_dir / name
    if not path.is_file():
        return {"file": f"work/sim/{name}", "points": 0, "changedAt": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    changed = datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds")
    return {"file": f"work/sim/{name}", "points": _points(sim_id, data) if isinstance(data, dict) else 0, "changedAt": changed}


def services(gateway: SandboxGateway | None, problem: str, sim_dir: Path, store: ResultStore) -> dict[str, Any]:
    """What the test bench runs on: the sandbox gateway, its trial, and each simulator as the sandbox sees it.

    A simulator's health is the health the sandbox reports for the studio's own device or connection to it.
    The studio itself never opens a connection to a simulator.
    """

    gateway_info: dict[str, Any] = {"state": "unreachable", "problem": problem}
    found: dict[tuple[str, str], dict[str, Any]] = {}
    if gateway is not None:
        try:
            gateway_info = {"state": gateway.status() or "unknown", "problem": ""}
            trial = gateway.trial()
            gateway_info["trial"] = {k: trial.get(k) for k in ("licenseMode", "trialSecondsLeft", "expired")}
            for resource in {s["resource"] for s in SIMULATORS}:
                for item in gateway.resources(resource):
                    found[(resource, str(item.get("name")))] = item
        except GatewayError as exc:
            gateway_info["problem"] = str(exc)
    latest_by_protocol: dict[str, dict[str, Any]] = {}
    for item in store.all():
        if item.get("protocol"):
            latest_by_protocol[item["protocol"]] = item
    faults: dict[str, Any] = {}
    try:
        faults = json.loads((sim_dir / "modbus-faults.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    simulators = []
    for sim in SIMULATORS:
        item = found.get((sim["resource"], sim["name"]))
        result = ((item or {}).get("healthchecks") or {}).get("status", {}).get("result") or {}
        if gateway is None or gateway_info.get("problem"):
            health = {"state": "unknown", "message": "The sandbox did not answer."}
        elif item is None:
            health = {"state": "not set up", "message": f"The sandbox has no {sim['name']} yet. The first check that uses it creates it."}
        elif not item.get("enabled", True):
            health = {"state": "disabled", "message": f"{sim['name']} is disabled in the sandbox."}
        else:
            health = {"state": "healthy" if result.get("healthy") else "unhealthy", "message": str(result.get("message") or "")}
        last = latest_by_protocol.get(sim["protocol"])
        row = {k: sim[k] for k in ("id", "label", "protocol", "speaks", "name")} | {"health": health, "serving": _served(sim_dir, sim["id"], sim["file"]),
               "lastUsedBy": {k: last[k] for k in ("target", "check", "status", "startedAt")} if last else None}
        if sim["id"] == "modbus":
            default = faults.get("default") or {}
            units = faults.get("units") or {}
            row["faults"] = {"mode": default.get("mode", "normal"), "units": {u: (v or {}).get("mode", "normal") for u, v in units.items()}}
        simulators.append(row)
    return {"gateway": gateway_info, "simulators": simulators, "note": NOTE}


def applicable(types: dict[str, IgnitionNode], target: str) -> list[str]:
    """The checks that apply to a UDT (or, for LIBRARY, to the whole library)."""

    if target == LIBRARY:
        return [c["id"] for c in LIBRARY_CHECKS]
    kind = protocol(types, target)
    return ["build"] + (["sim", "opcua"] if kind else []) + (["faults"] if kind == "Modbus" else [])


def rows(types: dict[str, IgnitionNode]) -> list[dict[str, Any]]:
    """One row per UDT, in library order."""

    return [{"id": t, "name": t.split("/")[-1], "folder": "/".join(t.split("/")[:-1]), "protocol": protocol(types, t), "checks": applicable(types, t)} for t in types]


def outcome(check: str, result: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    """status (pass, fail, skipped), a one-line summary, and the detail worth keeping, from a check's own result."""

    if check == "build":
        checks = result.get("checks") or []
        sandbox = checks[-1] if checks else {}
        failed = [c["title"] for c in checks[:-1] if c.get("status") == "fail"]
        if failed:
            status, summary = "fail", "Studio checks failed: " + ", ".join(failed) + ". " + str(sandbox.get("summary") or "")
        else:
            status = {"pass": "pass", "fail": "fail"}.get(sandbox.get("status"), "skipped")
            summary = str(sandbox.get("summary") or "")
        detail = {"checks": [{k: c.get(k) for k in ("id", "title", "status", "summary")} | {"details": (c.get("details") or [])[:200]} for c in checks],
                  "build": result.get("build"), "readyForTest": result.get("readyForTest"), "productionReady": result.get("productionReady")}
        return status, summary.strip(), detail
    if check == "faceplates":
        sandbox = result.get("sandbox") or {}
        status = {"pass": "pass", "fail": "fail"}.get(sandbox.get("status"), "skipped")
        return status, str(sandbox.get("summary") or ""), {"views": result.get("views"), "sandbox": sandbox}
    status = result.get("status") if result.get("status") in ("pass", "fail", "skipped") else "fail"
    keep = {k: result[k] for k in ("protocol", "points", "scenarios", "skipped", "details", "watch") if k in result}
    if check == "faults":
        keep["protocol"] = "Modbus"
    return status, str(result.get("summary") or ""), keep


class ResultStore:
    """Every test bench result, oldest first, in work/testbench."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.lines = folder / "results.jsonl"
        self.runs = folder / "runs"
        self._lock = threading.Lock()
        self._last = ""

    def _new_id(self, when: datetime) -> str:
        stamp = f"{when:%Y%m%d-%H%M%S}-{when.microsecond // 1000:03d}"
        if stamp <= self._last:  # two results in one millisecond: still unique and in order
            stamp = self._last[:16] + f"{min(int(self._last[16:]) + 1, 999):03d}"
        self._last = stamp
        return stamp

    def add(self, record: dict[str, Any], detail: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self.runs.mkdir(parents=True, exist_ok=True)
            record = {"id": self._new_id(datetime.now()), **record}
            (self.runs / f"{record['id']}.json").write_text(json.dumps({"format": FORMAT, **record, "detail": detail, "note": NOTE}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            with self.lines.open("a", encoding="utf-8") as out:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
            return record

    def all(self) -> list[dict[str, Any]]:
        if not self.lines.is_file():
            return []
        found = []
        for line in self.lines.read_text(encoding="utf-8").splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue  # a line cut short by a crash; the rest still count
            if isinstance(item, dict) and "target" in item and "check" in item:
                found.append(item)
        return found

    def latest(self) -> dict[str, dict[str, Any]]:
        """{target: {check: newest record, with "previous" (the status before it) and "runs" (how many)}}."""

        out: dict[str, dict[str, Any]] = {}
        for item in self.all():
            cell = out.setdefault(item["target"], {})
            before = cell.get(item["check"])
            cell[item["check"]] = {**item, "previous": before["status"] if before else None, "runs": (before["runs"] if before else 0) + 1}
        return out

    def history(self, target: str, check: str, limit: int = 50) -> list[dict[str, Any]]:
        """The newest first."""

        return [item for item in reversed(self.all()) if item["target"] == target and item["check"] == check][:limit]

    def run(self, run_id: str) -> dict[str, Any] | None:
        if not RUN_ID.fullmatch(run_id or ""):
            return None
        path = self.runs / f"{run_id}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


class Runner:
    """Runs queued checks one at a time on a background thread and stores each result.

    checks maps a check id to a function of the target (a UDT id, or LIBRARY) that returns the check's own result.
    context() says what the checks ran against, for example the workspace file and commit.
    """

    def __init__(self, store: ResultStore, checks: dict[str, Callable[[str], dict[str, Any]]], context: Callable[[], dict[str, Any]] = dict, clock: Callable[[], float] = time.time) -> None:
        self.store = store
        self.checks = checks
        self.context = context
        self.clock = clock
        self._lock = threading.Lock()
        self._queue: deque[tuple[str, str]] = deque()
        self._current: dict[str, Any] | None = None
        self._thread: threading.Thread | None = None
        self._done = 0
        self._failed = 0
        self._batch = 0

    @property
    def busy(self) -> bool:
        with self._lock:
            return bool(self._current or self._queue)

    def submit(self, jobs: list[tuple[str, str]]) -> dict[str, Any]:
        """Queue (target, check) jobs. A job already queued or running is not queued twice."""

        with self._lock:
            if not (self._current or self._queue):
                self._done = self._failed = self._batch = 0
            waiting = set(self._queue) | ({(self._current["target"], self._current["check"])} if self._current else set())
            for job in jobs:
                if job[1] not in self.checks:
                    raise ValueError(f"No such check: {job[1]}")
                if job not in waiting:
                    self._queue.append(job)
                    waiting.add(job)
                    self._batch += 1
            if self._queue and not (self._thread and self._thread.is_alive()):
                self._thread = threading.Thread(target=self._work, name="testbench", daemon=True)
                self._thread.start()
        return self.status()

    def stop(self) -> dict[str, Any]:
        """Empty the queue. The check that is running finishes, so the sandbox is never left half set up."""

        with self._lock:
            self._batch -= len(self._queue)
            self._queue.clear()
        return self.status()

    def status(self) -> dict[str, Any]:
        with self._lock:
            current = dict(self._current) if self._current else None
            if current:
                current["seconds"] = round(self.clock() - current.pop("startedClock"))
            return {"running": current, "queued": [{"target": t, "check": c} for t, c in self._queue], "done": self._done, "failed": self._failed, "total": self._batch}

    def wait(self, timeout: float = 10) -> None:
        """For tests: wait until the queue is empty."""

        thread = self._thread
        if thread:
            thread.join(timeout)

    def _work(self) -> None:
        while True:
            with self._lock:
                if not self._queue:
                    self._current = None
                    return
                target, check = self._queue.popleft()
                started = datetime.now().astimezone()
                self._current = {"target": target, "check": check, "startedAt": started.isoformat(timespec="seconds"), "startedClock": self.clock()}
            begin = self.clock()
            try:
                status, summary, detail = outcome(check, self.checks[check](target))
            except Exception as exc:  # noqa: BLE001 - one failed check must not stop the queue
                status, summary, detail = "error", f"{type(exc).__name__}: {exc}", {}
            try:
                context = self.context()
            except Exception:  # noqa: BLE001
                context = {}
            record = {"target": target, "check": check, "status": status, "summary": summary,
                      "startedAt": started.isoformat(timespec="seconds"), "seconds": round(self.clock() - begin), **context}
            if detail.get("protocol"):
                record["protocol"] = detail["protocol"]  # which simulator it loaded
            self.store.add(record, detail)
            with self._lock:
                self._done += 1
                self._failed += status in ("fail", "error")
                self._current = None
