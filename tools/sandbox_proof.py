"""Run the Test bench's checks on the whole library and print the totals. Sandbox only.

This is the same as pressing Run on the Test bench page for every UDT and every check: it queues the
jobs through Forge's own HTTP API, waits, and prints how many passed. Forge does the work, against the
sandbox and the simulators only; this script talks only to Forge on 127.0.0.1. Results land in
work/testbench/ like any other Test bench run, so they also show on the page.

A pass says the sandbox behaved with DEMONSTRATION data. It approves nothing, signs off no address,
and makes nothing production-ready.

    python tools/sandbox_proof.py                       # every check (about 25 minutes)
    python tools/sandbox_proof.py --checks build,sim    # some checks only
    python tools/sandbox_proof.py --list                # say what would run, run nothing
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from collections import Counter
from typing import Any
from urllib.parse import urlsplit

LOCAL = {"127.0.0.1", "localhost", "::1"}


def call(base: str, path: str, body: Any = None) -> Any:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def plan(bench: dict[str, Any], wanted: set[str] | None) -> list[dict[str, str]]:
    """Every (target, check) the Test bench would run: the library checks first, then each UDT's."""
    jobs = [{"target": bench["library"], "check": c["id"]} for c in bench["libraryChecks"]]
    jobs += [{"target": row["id"], "check": check} for row in bench["rows"] for check in row["checks"]]
    return [job for job in jobs if wanted is None or job["check"] in wanted]


def summarize(latest: dict[str, dict[str, Any]], jobs: list[dict[str, str]], since: str) -> tuple[Counter, list[str]]:
    totals: Counter = Counter()
    problems = []
    for job in jobs:
        result = (latest.get(job["target"]) or {}).get(job["check"])
        if not result or str(result.get("startedAt", "")) < since:
            status = "not run"
        else:
            status = result.get("status", "fail")
        totals[(job["check"], status)] += 1
        if status != "pass":
            problems.append(f"{job['check']:<10} {status:<8} {job['target'] or '(whole library)'}: {(result or {}).get('summary', '')}")
    return totals, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8420", help="Forge on this PC")
    parser.add_argument("--checks", help="Comma-separated check ids: build, sim, opcua, faults, faceplates")
    parser.add_argument("--list", action="store_true", help="Say what would run, and run nothing")
    args = parser.parse_args(argv)
    base = args.url.rstrip("/")
    if urlsplit(base).hostname not in LOCAL:
        print("Stopped: talk only to Forge on this PC (127.0.0.1, localhost or ::1).", file=sys.stderr)
        return 1

    bench = call(base, "/api/v1/testbench")
    wanted = set(args.checks.split(",")) if args.checks else None
    jobs = plan(bench, wanted)
    counts = Counter(job["check"] for job in jobs)
    print(f"{len(jobs)} check(s) on {bench['source']}: " + ", ".join(f"{n} {c}" for c, n in counts.items()))
    if bench.get("unsaved"):
        print("Note: Forge has unsaved edits. The checks run on what is open, not on the file.")
    if args.list or not jobs:
        return 0
    if bench["runner"].get("running") or bench["runner"].get("queued"):
        print("Stopped: the Test bench is already running. Wait for it, or stop it on the Test bench page.", file=sys.stderr)
        return 1

    since = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - 1))
    call(base, "/api/v1/testbench/run", {"jobs": jobs})
    while True:
        time.sleep(10)
        runner = call(base, "/api/v1/testbench")["runner"]
        if not runner.get("running") and not runner.get("queued"):
            break
        current = runner.get("running") or {}
        print(f"  {runner.get('done', 0) + runner.get('failed', 0)} of {runner.get('total', 0)} done; now {current.get('check', '')} {current.get('target', '')}", flush=True)

    totals, problems = summarize(call(base, "/api/v1/testbench")["latest"], jobs, since)
    print("\nResults (sandbox and DEMONSTRATION data only):")
    for check in counts:
        passed = totals[(check, "pass")]
        print(f"  {check:<10} {passed} of {counts[check]} passed")
    if problems:
        print("\nNot passed:")
        print("\n".join("  " + line for line in problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
