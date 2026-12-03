"""Tiny content-addressed disk cache for expensive, deterministic computations.

Some derived views (betweenness centrality is ~25 s on the live graph) are pure functions of the
canonical graph. We key their cached JSON on the graph's ``graph_digest`` (ADR 0001): the same
graph always yields the same digest, so a hit is provably the right answer and a digest change
(new data / new code) misses cleanly. The cache survives process restarts, so the heavy compute
runs once per distinct graph rather than once per server boot.

We also GC: when we write a new cache file for ``name``, sibling files for the *same name* with a
different digest are removed. So the cache grows linearly with the number of distinct cached views,
not with the number of historical snapshots ever loaded.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

CACHE_DIR = Path(__file__).resolve().parents[3] / "data" / "cache"


def _cache_path(name: str, key: str) -> Path:
    return CACHE_DIR / f"{name}-{key[:16]}.json"


def cached_json(name: str, key: str, compute: Callable[[], Any]) -> Any:
    """Return cached JSON for (name, key) if present, else compute, persist, and return it.

    On every persist, evict sibling ``<name>-*.json`` files whose key does not match — keeping
    only the current digest's blob so stale snapshots don't accumulate.
    """
    path = _cache_path(name, key)
    if path.exists():
        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, OSError):
            pass  # corrupt/unreadable cache → recompute
    value = compute()
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
        for stale in CACHE_DIR.glob(f"{name}-*.json"):
            if stale != path:
                # Best-effort GC; never break the cache write on cleanup failure.
                with suppress(OSError):
                    stale.unlink()
    except OSError:
        pass  # cache is an optimisation; never fail the request because we can't write it
    return value
