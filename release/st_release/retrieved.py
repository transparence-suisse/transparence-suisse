"""Keep `harvest/public/data/_retrieved.json` current: the download date of every harvested file the ledger reads.

    python -m st_release.retrieved --update      # after a harvest: files changed since the last commit get today's date
    python -m st_release.retrieved --check       # every adapter input has a date (exit 1 otherwise)

The adapters state these dates as the retrieval time of each observation and the datasheet shows them per
source. Standard library only; the list of inputs is read from the adapters.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "harvest" / "public" / "data"
TABLE = DATA / "_retrieved.json"


def adapter_inputs() -> set[str]:
    import importlib
    import pkgutil

    from st_adapters.base import REGISTRY

    pkg = importlib.import_module("st_adapters.sources")
    for m in pkgutil.iter_modules(pkg.__path__):
        importlib.import_module(f"st_adapters.sources.{m.name}")
    return {f for a in REGISTRY.values() for f in a.inputs}


def changed_files(data: Path = DATA) -> set[str]:
    """Data files that differ from the last commit (rewritten by this harvest)."""
    out = subprocess.run(["git", "status", "--porcelain", "--", str(data)], capture_output=True, text=True,
                         check=True, cwd=REPO).stdout
    return {Path(line[3:].strip().strip('"')).name for line in out.splitlines() if line.strip()}


def update(table: dict, changed: set[str], inputs: set[str], today: date, note: str = "downloaded") -> list[str]:
    """Give every changed adapter input today's date. Returns the names updated."""
    done = []
    for name in sorted(changed & inputs):
        table["files"][name] = {"date": today.isoformat(), "evidence": f"{note} by the refresh of {today.isoformat()}"}
        done.append(name)
    return done


def missing(table: dict, inputs: set[str]) -> list[str]:
    return sorted(inputs - set(table["files"]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--update", action="store_true")
    g.add_argument("--check", action="store_true")
    ap.add_argument("--note", default="downloaded", help="how the files came about (with --update)")
    a = ap.parse_args(argv)
    table = json.loads(TABLE.read_text(encoding="utf-8"))
    inputs = adapter_inputs()
    if a.update:
        done = update(table, changed_files(), inputs, date.today(), a.note)
        TABLE.write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"download dates updated: {', '.join(done) or 'none'}")
    gaps = missing(table, inputs)
    for name in gaps:
        print(f"no download date for {name}")
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
