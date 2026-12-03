"""Contract tests for the side-car loaders (``apps/api/sl_api/loaders.py``).

If a producer script (``scripts/fetch_business.py``, ``scripts/fetch_votes.py`` …) changes the JSON
shape, the API would silently render ``undefined`` in the UI. These tests pin the keys the loaders
extract and the mtime-cache contract.
"""

from __future__ import annotations

import json
from pathlib import Path

from sl_api import loaders


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def test_missing_files_return_empty_defaults(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """Every loader must tolerate a missing file — the dev API has to keep running with no data."""
    monkeypatch.setattr(loaders, "DATA_DIR", tmp_path)
    monkeypatch.setattr(loaders, "PHOTOS_PATH", tmp_path / "mp_photos.json")
    monkeypatch.setattr(loaders, "LEGIS_PATH", tmp_path / "legislative.json")
    monkeypatch.setattr(loaders, "VOTING_PATH", tmp_path / "voting.json")
    monkeypatch.setattr(loaders, "ZEFIX_PATH", tmp_path / "zefix_uids.json")
    monkeypatch.setattr(loaders, "SNAPSHOT_PATH", tmp_path / "snapshots" / "parliament_live.json")
    loaders._cache.clear()

    assert loaders.load_photos() == {}
    assert loaders.load_legislative_totals() == {}
    v = loaders.load_voting()
    assert v["votes_analyzed"] == 0 and v["party_cohesion"] == [] and v["party_pair_agreement"] == []

    sm = loaders.source_manifest()
    assert set(sm) == {"snapshot", "voting", "legislative", "photos", "zefix"}
    assert all(row["exists"] is False and row["modified"] is None for row in sm.values())


def test_photos_loader_keys_by_person_number(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(loaders, "PHOTOS_PATH", tmp_path / "mp_photos.json")
    loaders._cache.clear()
    _write_json(
        loaders.PHOTOS_PATH,
        [
            {"person_number": "4001", "photo_url": "https://x/a.jpg", "source": "Wikimedia"},
            {"person_number": "", "photo_url": "https://x/orphan.jpg"},  # missing PN → dropped
            {"person_number": "4002"},  # missing photo_url → dropped
        ],
    )
    out = loaders.load_photos()
    assert set(out) == {"4001"}
    assert out["4001"]["photo_url"].endswith("a.jpg")


def test_legislative_loader_returns_aggregates_only(
    monkeypatch, tmp_path: Path,  # type: ignore[no-untyped-def]
) -> None:
    monkeypatch.setattr(loaders, "LEGIS_PATH", tmp_path / "legislative.json")
    loaders._cache.clear()
    _write_json(
        loaders.LEGIS_PATH,
        {
            "since": "2024-01-01",
            "members_with_activity": 2,
            "authored_total": 3,
            "cosigned_total": 7,
            "sectors": {"finance": 2},
        },
    )
    totals = loaders.load_legislative_totals()
    assert totals["authored_total"] == 3
    assert totals["sectors"] == {"finance": 2}
    assert "members" not in totals


def test_voting_loader_round_trip(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(loaders, "VOTING_PATH", tmp_path / "voting.json")
    loaders._cache.clear()
    _write_json(
        loaders.VOTING_PATH,
        {
            "since": "2026-01-01",
            "votes_analyzed": 42,
            "members_analyzed": 200,
            "min_shared": 5,
            "party_cohesion": [{"party": "P", "cohesion": 0.9, "pairs": 100}],
            "party_pair_agreement": [],
        },
    )
    v = loaders.load_voting()
    assert v["votes_analyzed"] == 42
    assert v["party_cohesion"][0]["party"] == "P"


def test_mtime_invalidation_refreshes_cache(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """Replacing the underlying file surfaces in the next call — without restarting the server."""
    monkeypatch.setattr(loaders, "PHOTOS_PATH", tmp_path / "mp_photos.json")
    loaders._cache.clear()
    _write_json(loaders.PHOTOS_PATH, [{"person_number": "1", "photo_url": "u1"}])
    assert "1" in loaders.load_photos()

    # Rewrite with a different person; bump mtime so the loader sees it as a fresh file.
    new_mtime = loaders.PHOTOS_PATH.stat().st_mtime + 5
    _write_json(loaders.PHOTOS_PATH, [{"person_number": "2", "photo_url": "u2"}])
    import os
    os.utime(loaders.PHOTOS_PATH, (new_mtime, new_mtime))

    fresh = loaders.load_photos()
    assert set(fresh) == {"2"}, "cache must invalidate when the file mtime changes"


def test_source_manifest_marks_existing_files(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(loaders, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(loaders, "SNAPSHOT_PATH", tmp_path / "snapshots" / "parliament_live.json")
    monkeypatch.setattr(loaders, "VOTING_PATH", tmp_path / "voting.json")
    monkeypatch.setattr(loaders, "LEGIS_PATH", tmp_path / "legislative.json")
    monkeypatch.setattr(loaders, "PHOTOS_PATH", tmp_path / "mp_photos.json")
    monkeypatch.setattr(loaders, "ZEFIX_PATH", tmp_path / "zefix_uids.json")
    _write_json(loaders.SNAPSHOT_PATH, {})
    _write_json(loaders.VOTING_PATH, {})

    sm = loaders.source_manifest()
    assert sm["snapshot"]["exists"] is True and sm["snapshot"]["modified"]
    assert sm["voting"]["exists"] is True
    assert sm["legislative"]["exists"] is False and sm["legislative"]["modified"] is None
