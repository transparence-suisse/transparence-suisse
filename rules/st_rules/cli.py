"""CLI: python -m st_rules check [--ledger PATH] [--root PATH]

Prints one line per violation as `RULE file:line message`; exit 1 on any violation of a
blocking rule. `numbers-in-prose` is a warning: printed with a `warning:` prefix, never
affects the exit code.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from st_rules import contact_details, layers, ledger, numbers, person_metrics, person_ranking, private_persons, retraction
from st_rules.common import Violation, find_root


def run_all(root: Path, ledger_path: Path | None = None) -> tuple[list[Violation], list[Violation]]:
    """Return (blocking violations, warnings)."""
    blocking = (
        retraction.check(root) + layers.check(root) + person_ranking.check(root) + person_metrics.check(root)
        + private_persons.check(root) + contact_details.check(root, ledger_path)
    )
    if ledger_path is not None:
        blocking += ledger.check(ledger_path, root)
    return blocking, numbers.check(root)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="st_rules")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="run the publication rules")
    c.add_argument("--ledger", type=Path, help="ledger snapshot JSON to integrity-check")
    c.add_argument("--root", type=Path, help="repo root (default: auto-detect)")
    args = ap.parse_args(argv)

    root = (args.root or find_root()).resolve()
    blocking, warnings = run_all(root, args.ledger)
    for x in blocking:
        print(x)
    for x in warnings:
        print(f"warning: {x}")
    print(f"st_rules: {len(blocking)} violation(s), {len(warnings)} warning(s)", file=sys.stderr)
    return 1 if blocking else 0
