"""Commit the working copy into this git repository. Never pushes.

Only files under library/ can be written, and the commit names exactly those
files, so other work in progress in the repository is never swept in.
Sharing (git push) stays a deliberate step a person runs.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

Runner = Callable[..., subprocess.CompletedProcess]


class RepoError(ValueError):
    pass


def library_target(root: Path, relative: str) -> Path:
    cleaned = str(relative or "").replace("\\", "/").strip().lstrip("/")
    if not cleaned.endswith(".json"):
        raise RepoError("The file must end in .json, for example library/udts/my-site.json.")
    target = (root / cleaned).resolve()
    library = (root / "library").resolve()
    if library not in target.parents:
        raise RepoError("Only files under library/ can be committed from the editor.")
    if target.name.endswith(".addresses.json"):
        raise RepoError("Pick the UDT file. Its address records are committed next to it.")
    return target


def git(root: Path, args: list[str], runner: Runner = subprocess.run) -> str:
    if shutil.which("git") is None:
        raise RepoError("git is not installed on this PC.")
    done = runner(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        raise RepoError((done.stderr or done.stdout or f"git {' '.join(args)} failed").strip()[:500])
    return done.stdout


def head_text(root: Path, target: Path, runner: Runner = subprocess.run) -> str | None:
    relative = target.relative_to(root.resolve()).as_posix()
    try:
        return git(root, ["show", f"HEAD:{relative}"], runner)
    except RepoError:
        return None


def commit(root: Path, target: Path, document: dict[str, Any], addresses: dict[str, Any] | None, message: str, runner: Runner = subprocess.run) -> dict[str, Any]:
    text = str(message or "").strip()
    if len(text) < 5:
        raise RepoError("Write a short commit message that says what changed.")
    git(root, ["rev-parse", "--is-inside-work-tree"], runner)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    files = [target]
    if addresses and addresses.get("records"):
        sidecar = target.with_name(target.stem + ".addresses.json")
        sidecar.write_text(json.dumps(addresses, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        files.append(sidecar)
    relative = [path.relative_to(root.resolve()).as_posix() for path in files]
    git(root, ["add", "--", *relative], runner)
    status = git(root, ["status", "--porcelain", "--", *relative], runner)
    if not status.strip():
        return {"committed": False, "files": relative, "message": "Nothing changed in these files since the last commit."}
    git(root, ["commit", "-m", text, "--", *relative], runner)
    sha = git(root, ["rev-parse", "--short", "HEAD"], runner).strip()
    return {"committed": True, "files": relative, "commit": sha, "message": f"Committed {sha}. Nothing was pushed."}
