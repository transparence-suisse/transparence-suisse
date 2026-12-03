#!/usr/bin/env python
"""Precompute the centrality payload for the current snapshot.

Betweenness centrality (Brandes in pure Python) takes ~25–35 s on the ~2k-node live graph. This
script computes it once and writes ``data/snapshots/centrality_<digest>.json`` so the API can
serve it instantly on a fresh checkout — no cold-compute on the first request.

The artifact is keyed by ``graph_digest``: a new snapshot (different digest) is a clean miss,
which is exactly what you want.

Run after ``scripts/ingest_live.py``:
    python scripts/precompute_centrality.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import REPO
from sl_api.graph_state import get_state
from sl_api.routers.network import _compute_centrality
from sl_reconciliation import graph_digest

OUT_DIR = REPO / "data" / "snapshots"


def main() -> None:
    state = get_state()
    digest = graph_digest(state.store.nodes, state.store.edges)
    out_path = OUT_DIR / f"centrality_{digest[:16]}.json"
    print(f"Computing centrality for digest {digest[:16]}… ({state.store.count_nodes()} nodes)")
    payload = _compute_centrality()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload))
    print(f"Wrote {out_path.relative_to(REPO)} ({out_path.stat().st_size} bytes)")
    # GC stale centrality artifacts: keep only the current digest.
    for old in OUT_DIR.glob("centrality_*.json"):
        if old != out_path:
            old.unlink()
            print(f"Removed stale {old.name}")


if __name__ == "__main__":
    main()
