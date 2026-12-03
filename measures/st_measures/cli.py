"""Run all measurements: python -m st_measures.cli [--only NAME ...]

Each module in st_measures (except envelope/cli) exposes `run() -> list[Measurement]`.
"""

from __future__ import annotations

import argparse
import importlib
import pkgutil

import st_measures

SKIP = {"envelope", "cli", "fedlex", "lead_extracts", "__main__"}


def modules() -> list[str]:
    return sorted(m.name for m in pkgutil.iter_modules(st_measures.__path__) if m.name not in SKIP)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args(argv)
    for name in args.only or modules():
        mod = importlib.import_module(f"st_measures.{name}")
        for m in mod.run():
            print(f"{name}: wrote {m.write()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
