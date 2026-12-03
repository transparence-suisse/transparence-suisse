from pathlib import Path

from sl_analytics import compute_all, interlock_significance
from sl_ingestion.parliament import ingest_from_fixtures
from sl_ledger import InMemoryLedger
from sl_reconciliation import InMemoryGraphStore, reconcile

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "parliament"


def _graph() -> InMemoryGraphStore:
    led = InMemoryLedger()
    ingest_from_fixtures(led, FIXTURES)
    store = InMemoryGraphStore()
    reconcile(led, store)
    return store


def test_significance_is_well_formed_and_matches_observed() -> None:
    store = _graph()
    sig = interlock_significance(store, iterations=50, seed=1)
    # observed must equal the descriptive count
    assert sig.observed == len(compute_all(store).person_co_mandates)
    assert 0.0 <= sig.p_value <= 1.0
    assert sig.iterations == 50
    assert isinstance(sig.z_score, float)


def test_significance_is_deterministic_with_seed() -> None:
    store = _graph()
    a = interlock_significance(store, iterations=40, seed=7)
    b = interlock_significance(store, iterations=40, seed=7)
    assert a.as_dict() == b.as_dict()
