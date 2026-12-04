"""Refresh guard: stop a data refresh that lost data.

A source that is down, renamed a field or started answering with an error page usually does not make a fetch
script fail; it makes it write a smaller file. Published, that silently deletes records. This compares the
data package of the last commit with the one the refresh just wrote and stops on:

- a resource that disappeared,
- a row count that fell by more than ``--max-row-drop`` (default 5 %),
- a file without row count (one document per file) that shrank by more than ``--max-byte-drop`` (default 20 %).

    python -m st_release.refresh_guard [--base HEAD] [--repo .]

Growth is never an error; it is listed so the person running the refresh can read it before publishing.
Exit code 0 = fine, 1 = stop.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

PKG = "harvest/public/data/datapackage.json"
DATA = "harvest/public/data"


def _resources(pkg: dict) -> dict[str, dict]:
    return {r["path"]: r for r in pkg.get("resources", []) if r.get("path")}


def _git_show(repo: Path, rev: str, path: str) -> bytes | None:
    try:
        return subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"], check=True,
                              capture_output=True).stdout
    except subprocess.CalledProcessError:
        return None


def compare(old_pkg: dict, new_pkg: dict, old_size: dict[str, int | None], new_size: dict[str, int | None],
            max_row_drop: float = 0.05, max_byte_drop: float = 0.20) -> tuple[list[str], list[str]]:
    """(problems, notes). Pure function so the thresholds are testable without git."""
    problems: list[str] = []
    notes: list[str] = []
    old, new = _resources(old_pkg), _resources(new_pkg)
    for path, o in sorted(old.items()):
        n = new.get(path)
        if n is None:
            problems.append(f"{path}: resource is gone")
            continue
        orow, nrow = o.get("rowCount"), n.get("rowCount")
        if isinstance(orow, int) and isinstance(nrow, int) and orow > 1:
            change = (nrow - orow) / orow
            if change < -max_row_drop:
                problems.append(f"{path}: rows {orow} -> {nrow} ({change:+.1%})")
            elif nrow != orow:
                notes.append(f"{path}: rows {orow} -> {nrow} ({change:+.1%})")
            continue
        ob, nb = old_size.get(path), new_size.get(path)
        if ob and nb is not None:
            change = (nb - ob) / ob
            if change < -max_byte_drop:
                problems.append(f"{path}: size {ob} -> {nb} bytes ({change:+.1%})")
            elif abs(change) >= 0.01:
                notes.append(f"{path}: size {change:+.1%}")
        elif ob and nb is None:
            problems.append(f"{path}: file is missing")
    for path in sorted(set(new) - set(old)):
        notes.append(f"{path}: new resource")
    return problems, notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", type=Path, default=Path("."))
    ap.add_argument("--base", default="HEAD", help="git revision holding the data before the refresh")
    ap.add_argument("--max-row-drop", type=float, default=0.05)
    ap.add_argument("--max-byte-drop", type=float, default=0.20)
    a = ap.parse_args(argv)
    repo = a.repo.resolve()
    raw_old = _git_show(repo, a.base, PKG)
    if raw_old is None:
        print(f"refresh_guard: no {PKG} at {a.base}", file=sys.stderr)
        return 1
    old_pkg = json.loads(raw_old)
    new_pkg = json.loads((repo / PKG).read_text(encoding="utf-8"))
    old_size: dict[str, int | None] = {}
    new_size: dict[str, int | None] = {}
    for path in set(_resources(old_pkg)) | set(_resources(new_pkg)):
        b = _git_show(repo, a.base, f"{DATA}/{path}")
        old_size[path] = len(b) if b is not None else None
        f = repo / DATA / path
        new_size[path] = f.stat().st_size if f.is_file() else None
    problems, notes = compare(old_pkg, new_pkg, old_size, new_size, a.max_row_drop, a.max_byte_drop)
    for n in notes:
        print(f"  note: {n}")
    for p in problems:
        print(f"  STOP: {p}")
    print(f"refresh_guard: {len(problems)} problem(s), {len(notes)} change(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
