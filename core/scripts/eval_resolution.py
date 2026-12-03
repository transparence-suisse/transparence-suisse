#!/usr/bin/env python
"""Report entity-resolution quality against the labelled gold set, and calibrate the threshold."""

from __future__ import annotations

import sys
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import REPO
from sl_resolution import calibrate_threshold, evaluate, load_gold_pairs

GOLD = REPO / "data" / "fixtures" / "resolution" / "gold_pairs.json"


def main() -> None:
    pairs = load_gold_pairs(GOLD)
    persons = [p for p in pairs if p.kind == "person"]
    orgs = [p for p in pairs if p.kind == "org"]
    print(f"gold pairs: {len(pairs)} ({len(persons)} person, {len(orgs)} org)")

    for name, subset in (("ALL", pairs), ("person", persons), ("org", orgs)):
        at95 = evaluate(subset, threshold=0.95)
        best_t, best = calibrate_threshold(subset)
        print(f"\n[{name}] @0.95 → {at95.as_dict()}")
        print(f"[{name}] best  → t={best_t:.2f} {best.as_dict()}")


if __name__ == "__main__":
    main()
