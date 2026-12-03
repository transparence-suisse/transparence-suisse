from datetime import date
from pathlib import Path

from sl_ingestion.parliament import ingest_from_fixtures
from sl_ledger import InMemoryLedger
from sl_reconciliation import (
    InMemoryGraphStore,
    active_edges_as_of,
    graph_digest,
    reconcile,
)

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "parliament"


def _store() -> InMemoryGraphStore:
    led = InMemoryLedger()
    ingest_from_fixtures(led, FIXTURES)
    store = InMemoryGraphStore()
    reconcile(led, store)
    return store


def test_digest_is_stable_across_rebuilds() -> None:
    d1 = graph_digest(_store().nodes, _store().edges)
    d2 = graph_digest(_store().nodes, _store().edges)
    assert d1 == d2
    assert len(d1) == 64  # sha-256 hex


def test_digest_changes_when_graph_changes() -> None:
    store = _store()
    full = graph_digest(store.nodes, store.edges)
    # drop one edge → different digest
    store.edges.pop(next(iter(store.edges)))
    assert graph_digest(store.nodes, store.edges) != full


def test_as_of_excludes_future_validity() -> None:
    store = _store()
    # Hans' board mandate starts 2018-04-01; before that it was not yet valid.
    before = active_edges_as_of(store.edges, date(2017, 1, 1))
    after = active_edges_as_of(store.edges, date(2024, 1, 1))
    assert len(before) < len(after)
