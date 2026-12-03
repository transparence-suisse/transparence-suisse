"""Shared ``sys.path`` bootstrap for the standalone scripts in this directory.

Each ``scripts/<name>.py`` runs as a top-level module without ``uv sync`` having registered the
workspace packages on the import path. Rather than copy the same 7-line ``sys.path.insert`` block
into every script (which was previously the case and drifted across scripts), they all do::

    from _bootstrap import REPO  # noqa: F401 — side-effects on sys.path

The import alone wires up the workspace; ``REPO`` is re-exported for scripts that need the repo
root for snapshot / fixture paths.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Workspace packages, in dependency order. Inserted at the head of sys.path so a stale
# site-packages copy can never shadow them.
_SRC_ROOTS = (
    "packages/schema",
    "packages/provenance",
    "packages/ledger",
    "services/ingestion",
    "services/resolution",
    "services/reconciliation",
    "services/analytics",
    "apps/api",
)

for _rel in _SRC_ROOTS:
    _p = str(REPO / _rel)
    if _p not in sys.path:
        sys.path.insert(0, _p)
