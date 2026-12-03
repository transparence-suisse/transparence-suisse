"""End-to-end FastAPI surface tests.

Two pytest fixtures, two intents:

- ``client_fixtures`` — deterministic fixtures-only mode (snapshot ignored). Exact counts can be
  asserted because the synthetic input data is stable. Use this for any test that checks "does the
  pipeline land on the expected shape".
- ``client_live_or_fixtures`` — tolerant of either live-snapshot or fixtures data, asserts only on
  payload *shape*. Use this for "does the endpoint still answer / still have these keys" checks
  that should pass against whatever snapshot the dev machine happens to have on disk.

These two used to live in separate files (``test_api.py`` and ``test_endpoints.py``) with
overlapping ``test_unknown_entity_404`` / ``test_profile_is_enriched`` etc. Merging into one file
keeps the two intents explicit and avoids duplicating the same shape assertion twice.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client_fixtures(monkeypatch, tmp_path):  # type: ignore[no-untyped-def]
    """Deterministic-mode client: any on-disk live snapshot is hidden, so the API rebuilds the
    canonical graph from the synthetic fixtures only. Exact counts asserted here are reproducible
    across machines + CI."""
    from sl_api import graph_state

    monkeypatch.setattr(graph_state, "LIVE_SNAPSHOT", tmp_path / "absent.json")
    graph_state.get_state.cache_clear()
    from sl_api.app import app

    yield TestClient(app)
    graph_state.get_state.cache_clear()


@pytest.fixture(scope="module")
def client_live_or_fixtures():  # type: ignore[no-untyped-def]
    """Tolerant client: serves whatever snapshot the dev machine has loaded (live or fixtures).
    Shape-only assertions so this test set passes regardless of which snapshot is on disk."""
    from sl_api.app import app

    return TestClient(app)


# ---------------------------------------------------------------------------
# Fixtures-mode (deterministic counts)
# ---------------------------------------------------------------------------


def test_health(client_fixtures) -> None:  # type: ignore[no-untyped-def]
    assert client_fixtures.get("/health").json() == {"status": "ok"}


def test_summary_uses_fixtures(client_fixtures) -> None:  # type: ignore[no-untyped-def]
    body = client_fixtures.get("/api/summary").json()
    assert body["data_source"] == "fixtures"
    assert body["tier2"]["nodes"] == 14
    assert body["tier2"]["edges"] == 16


def test_entities_list_and_profile(client_fixtures) -> None:  # type: ignore[no-untyped-def]
    ents = client_fixtures.get("/api/entities").json()
    assert len(ents) == 14
    politician = next(e for e in ents if "POLITICIAN" in e["labels"])
    profile = client_fixtures.get(f"/api/entities/{politician['id']}").json()
    assert profile["ties"]
    # every tie carries provenance
    assert all(t["evidence_count"] >= 1 for t in profile["ties"])


def test_analytics_labelled_derived(client_fixtures) -> None:  # type: ignore[no-untyped-def]
    body = client_fixtures.get("/api/analytics").json()
    assert body["mode"] == "DERIVED"
    assert "not indicators of wrongdoing" in body["disclaimer"]


def test_index_json_renders(client_fixtures) -> None:  # type: ignore[no-untyped-def]
    r = client_fixtures.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "SwissLobby Transparency API"
    assert "/api/summary" in body["endpoints"]


def test_edge_evidence_and_observation_provenance(client_fixtures) -> None:  # type: ignore[no-untyped-def]
    ents = client_fixtures.get("/api/entities").json()
    pol = next(e for e in ents if "POLITICIAN" in e["labels"])
    profile = client_fixtures.get(f"/api/entities/{pol['id']}").json()
    tie = profile["ties"][0]
    ev = client_fixtures.get(f"/api/edges/{tie['edge_id']}/evidence").json()
    assert ev["corroboration"] >= 1
    assert ev["evidence"]
    obs = ev["evidence"][0]
    assert obs["source_name"]
    assert obs["document"]["uri"]
    # observation endpoint resolves the same id
    direct = client_fixtures.get(f"/api/observations/{tie['observation_ids'][0]}")
    assert direct.status_code == 200
    assert direct.json()["source_id"]


def test_unknown_observation_404(client_fixtures) -> None:  # type: ignore[no-untyped-def]
    assert client_fixtures.get("/api/observations/not-a-uuid").status_code == 404


# ---------------------------------------------------------------------------
# Live-or-fixtures shape checks
# ---------------------------------------------------------------------------


def test_summary_has_digest_and_coverage(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    d = client_live_or_fixtures.get("/api/summary").json()
    assert "graph_digest" in d and len(d["graph_digest"]) == 64
    assert "tier2" in d and "coverage" in d


def test_entities_directory_shape(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    rows = client_live_or_fixtures.get("/api/entities").json()
    assert isinstance(rows, list) and rows
    r = rows[0]
    for key in ("id", "type", "name", "connections", "weight"):
        assert key in r


def test_demographics_shape(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    d = client_live_or_fixtures.get("/api/demographics").json()
    assert d["n_members"] >= 0
    assert isinstance(d["parties"], list)
    assert "overall" in d["gender"] and isinstance(d["age"]["histogram"], list)


def test_voting_shape(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    d = client_live_or_fixtures.get("/api/voting").json()
    assert isinstance(d["party_cohesion"], list)
    assert not any("cross_party" in k for k in d)  # no pair of named members is published


def test_profile_is_enriched(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    rows = client_live_or_fixtures.get("/api/entities").json()
    person = next((r for r in rows if r["type"] == "PERSON"), None)
    if person is None:
        return  # no persons in this snapshot — nothing to assert
    p = client_live_or_fixtures.get(f"/api/entities/{person['id']}").json()
    assert "facts" in p and "blurb" in p and "ties" in p
    assert "photo" in p and "legislative" not in p  # no per-member counts
    assert "references" in p  # references list added by the audit-driven enrichment pass


def test_unknown_entity_404(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    assert client_live_or_fixtures.get("/api/entities/not-a-real-id").status_code == 404


def test_sectors_index_shape(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    d = client_live_or_fixtures.get("/api/sectors").json()
    assert isinstance(d["sectors"], list)
    for row in d["sectors"]:
        assert {"sector", "orgs", "members"} <= set(row)


def test_sector_drill_in_shape(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    d = client_live_or_fixtures.get("/api/sector/finance").json()
    assert d["sector"] == "finance"
    assert isinstance(d["orgs"], list) and not any(k.startswith("top_") for k in d)  # no ranking of persons


def test_party_and_canton_404_and_shape(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    assert client_live_or_fixtures.get("/api/party/Not-A-Real-Party").status_code == 404
    assert client_live_or_fixtures.get("/api/canton/Atlantis").status_code == 404
    rows = client_live_or_fixtures.get("/api/entities").json()
    party = next((r["party"] for r in rows if r["type"] == "PERSON" and r.get("party")), None)
    if party:
        d = client_live_or_fixtures.get(f"/api/party/{party}").json()
        assert d["n_members"] >= 1 and isinstance(d["members"], list)


def test_compare_validates_persons(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    rows = client_live_or_fixtures.get("/api/entities").json()
    persons = [r for r in rows if r["type"] == "PERSON"]
    if len(persons) >= 2:
        a, b = persons[0]["id"], persons[1]["id"]
        d = client_live_or_fixtures.get(f"/api/compare?a={a}&b={b}").json()
        for key in ("a", "b", "shared_mandates", "shared_sectors"):
            assert key in d
    assert client_live_or_fixtures.get("/api/compare?a=nope&b=alsonope").status_code == 400


def test_about_metadata_sources(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    # /api/summary's coverage dict must include every key the /about page renders.
    d = client_live_or_fixtures.get("/api/summary").json()
    for key in ("org_uid_coverage", "org_sector_coverage", "person_anchor_coverage"):
        assert key in d["coverage"]


def test_refresh_status_payload_shape(client_live_or_fixtures) -> None:  # type: ignore[no-untyped-def]
    # Disabled-by-default check: the field structure must always exist so the UI footer can render
    # the control regardless of SL_ALLOW_REFRESH.
    d = client_live_or_fixtures.get("/api/refresh/status").json()
    for key in (
        "status",
        "running",
        "started_at",
        "finished_at",
        "current_step",
        "steps",
        "failed_steps",
        "allowed",
        "cooldown_seconds",
        "ready_again_at",
    ):
        assert key in d
    assert isinstance(d["steps"], list) and "log_tail" not in d
