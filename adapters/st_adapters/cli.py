"""Build the Tier-1 ledger snapshot from harvested files.

    core/.venv/bin/python -m st_adapters.cli [--only NAME ...] [--out build/ledger.json]

Prints a per-adapter report (entities, observations, skipped reasons) and writes the
snapshot with ``sl_ledger.snapshot.dump_ledger``. Content-key dedup happens in the ledger.
"""

from __future__ import annotations

import argparse
import importlib
import pkgutil
from pathlib import Path

from sl_ledger import InMemoryLedger
from sl_ledger.snapshot import dump_ledger

import st_adapters
from st_adapters.base import HARVEST_DATA, REGISTRY, REPO_ROOT


def load_all() -> None:
    """Import every module in st_adapters.sources so adapters self-register."""
    pkg = importlib.import_module("st_adapters.sources")
    for mod in pkgutil.iter_modules(pkg.__path__):
        importlib.import_module(f"st_adapters.sources.{mod.name}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--data", type=Path, default=HARVEST_DATA)
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "build" / "ledger.json")
    args = ap.parse_args(argv)

    load_all()
    names = args.only or sorted(REGISTRY)
    ledger = InMemoryLedger()
    for name in names:
        adapter = REGISTRY[name]
        missing = [f for f in adapter.inputs if not (args.data / f).exists()]
        if missing:
            print(f"{name}: SKIPPED, missing inputs {missing}")
            continue
        res = adapter.run(args.data)
        ne = ledger.append_entities(res.entities)
        no = ledger.append_many(res.observations)
        skipped = ", ".join(f"{k}={v}" for k, v in res.skipped.most_common()) or "none"
        print(f"{name}: entities {ne}/{len(res.entities)}, observations {no}/{len(res.observations)}, skipped: {skipped}")
    counts = dump_ledger(ledger, args.out)
    print(f"wrote {args.out}: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

__all__ = ["main", "st_adapters"]
