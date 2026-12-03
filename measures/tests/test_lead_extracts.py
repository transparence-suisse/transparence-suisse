"""The lead-extract snapshot: scalars only, and equal to the local lead files when they exist."""

import hashlib
import json

import pytest

from st_measures import lead_extracts as LE
from st_measures import register_gaps as G


def test_snapshot_holds_only_scalars():
    snap = LE.load()
    for f, entry in snap["files"].items():
        assert f in LE.lead_files(), f
        for k, v in entry["values"].items():
            assert isinstance(v, (bool, int, float, str)), (f, k)


def test_every_lead_citation_is_in_the_snapshot():
    snap = LE.load()
    leads = LE.lead_files()
    for gap in G.load_definitions()["gaps"]:
        for e in gap["evidence"]:
            if e["file"] in leads:
                LE.lookup(snap, e["file"], e["path"], e.get("agg"))


def test_gap_evidence_cites_the_snapshot_for_lead_files():
    assert G.evidence_source("leads.json") == G.LEAD_SNAPSHOT_SOURCE
    assert G.evidence_source("procurement.json") == "harvest/public/data/procurement.json"


def test_snapshot_matches_local_lead_files():
    snap = LE.load()
    checked = 0
    for f, entry in snap["files"].items():
        src = LE.PUBLIC / f
        if not src.exists():
            continue
        data = json.loads(src.read_text(encoding="utf-8"))
        for k, v in entry["values"].items():
            path, _, agg = k.partition("|")
            assert G._aggregate(G.resolve_path(data, path), agg or None) == v, (f, k)
        assert hashlib.sha256(src.read_bytes()).hexdigest() == entry["sha256"], f"{f} changed: refresh the snapshot"
        checked += 1
    if not checked:
        pytest.skip("no local lead files (clean checkout)")


def test_every_cli_module_has_run():
    import importlib

    from st_measures import cli
    for name in cli.modules():
        assert callable(getattr(importlib.import_module(f"st_measures.{name}"), "run", None)), name
