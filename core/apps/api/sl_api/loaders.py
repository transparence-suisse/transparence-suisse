"""On-disk JSON side-cars served at the API layer (no graph mutation).

Each loader is mtime-cached: a stale file is re-read at most once per request, so re-running the
producer scripts (``scripts/fetch_photos.py`` etc.) is reflected immediately, without restarting
the server. Treat these files as read-only inputs.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any

_log = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data"

PHOTOS_PATH = DATA_DIR / "mp_photos.json"
LEGIS_PATH = DATA_DIR / "legislative.json"
VOTING_PATH = DATA_DIR / "voting.json"
ZEFIX_PATH = DATA_DIR / "zefix_uids.json"
SNAPSHOT_PATH = DATA_DIR / "snapshots" / "parliament_live.json"

_lock = Lock()
_cache: dict[Path, tuple[float | None, Any]] = {}


def _mtime(path: Path) -> float | None:
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def _read_json(path: Path, default: Any) -> Any:
    """Read a JSON file with the smallest cache that still invalidates on disk change.

    Keying on the file's mtime means a fresh write from the fetcher scripts is picked up on the
    next call without restarting the server. The full read-and-parse runs under the lock so two
    concurrent readers don't both pay the parse cost. A missing file falls back to ``default``
    silently ("no data yet"); a corrupt or unreadable file logs a warning before falling back.
    """
    mtime = _mtime(path)
    with _lock:
        cached = _cache.get(path)
        if cached is not None and cached[0] == mtime:
            return cached[1]
        if mtime is None:
            value: Any = default
        else:
            try:
                value = json.loads(path.read_text())
            except (OSError, json.JSONDecodeError) as exc:
                _log.warning(
                    "loaders: failed to read %s (%s: %s) — using fallback default",
                    path,
                    exc.__class__.__name__,
                    exc,
                )
                value = default
        _cache[path] = (mtime, value)
        return value


# Memo for ``load_photos`` derived shape: keying on PHOTOS_PATH mtime gives O(1) re-reads. The
# raw list cache + this derived-dict cache live side by side, so callers don't recompute the
# keyed-by-PersonNumber dict on every hit.
_photos_derived: tuple[float | None, dict[str, dict[str, str]]] | None = None


def load_photos() -> dict[str, dict[str, str]]:
    """Wikimedia portrait records keyed by PersonNumber (from scripts/fetch_photos.py)."""
    global _photos_derived
    mtime = _mtime(PHOTOS_PATH)
    if _photos_derived is not None and _photos_derived[0] == mtime:
        return _photos_derived[1]
    rows = _read_json(PHOTOS_PATH, default=[])
    keyed = {
        r["person_number"]: r for r in rows if r.get("person_number") and r.get("photo_url")
    }
    _photos_derived = (mtime, keyed)
    return keyed


def load_legislative_totals() -> dict[str, Any]:
    """Aggregate legislative activity (business per sector and type), without any member names or
    per-member counts. From scripts/fetch_business.py."""
    rec = _read_json(LEGIS_PATH, default={})
    return rec if isinstance(rec, dict) else {}


def load_voting() -> dict[str, Any]:
    """Roll-call voting cohesion per party and agreement per party pair. From scripts/fetch_votes.py."""
    empty = {"votes_analyzed": 0, "party_cohesion": [], "party_pair_agreement": []}
    return _read_json(VOTING_PATH, default=empty)


def source_manifest() -> dict[str, dict[str, Any]]:
    """Per-side-car freshness info ({path, exists, modified}). Surfaced in /api/summary so the UI
    can show each panel's data-as-of independently, not just the main snapshot's."""
    paths = {
        "snapshot": SNAPSHOT_PATH,
        "voting": VOTING_PATH,
        "legislative": LEGIS_PATH,
        "photos": PHOTOS_PATH,
        "zefix": ZEFIX_PATH,
    }
    out: dict[str, dict[str, Any]] = {}
    for key, path in paths.items():
        mtime = _mtime(path)
        out[key] = {
            "path": os.path.relpath(path, REPO_ROOT),
            "exists": mtime is not None,
            "modified": None
            if mtime is None
            else datetime.fromtimestamp(mtime, tz=UTC).date().isoformat(),
        }
    return out
