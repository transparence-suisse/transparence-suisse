from pathlib import Path
from uuid import UUID

from sl_analytics import compute_all, degree_centrality, mandate_concentration
from sl_ingestion.parliament import ingest_from_fixtures
from sl_ledger import InMemoryLedger
from sl_reconciliation import InMemoryGraphStore, reconcile
from sl_schema import Lang, NodeType

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "parliament"


def _graph() -> InMemoryGraphStore:
    led = InMemoryLedger()
    ingest_from_fixtures(led, FIXTURES)
    store = InMemoryGraphStore()
    reconcile(led, store)
    return store


def _person(store: InMemoryGraphStore, anchor_id: str) -> UUID:
    return next(
        n.id
        for n in store.nodes.values()
        if n.anchor_scheme == "parliament/PersonNumber" and n.anchor_id == anchor_id
    )


def _org(store: InMemoryGraphStore, name: str) -> UUID:
    return next(
        n.id
        for n in store.nodes.values()
        if n.type is NodeType.ORGANIZATION and n.canonical_name.preferred(Lang.DE) == name
    )


class TestDescriptiveMetrics:
    def test_report_is_labelled_derived(self) -> None:
        assert compute_all(_graph()).mode == "DERIVED"

    def test_shared_board_creates_person_co_mandate(self) -> None:
        store = _graph()
        hans, luca = _person(store, "4001"), _person(store, "4003")
        muster = _org(store, "Muster Holding AG")
        report = compute_all(store)
        match = [
            il
            for il in report.person_co_mandates
            if {il.a, il.b} == {hans, luca}
        ]
        assert len(match) == 1
        assert muster in match[0].shared  # they interlock specifically via Muster Holding AG

    def test_shared_committee_detected(self) -> None:
        store = _graph()
        hans, luca = _person(store, "4001"), _person(store, "4003")
        report = compute_all(store)
        assert any({il.a, il.b} == {hans, luca} for il in report.committee_co_membership)

    def test_org_interlock_via_shared_director(self) -> None:
        # Muster Holding AG and Verein für Beispielkultur both list Hans → interlocked.
        store = _graph()
        muster = _org(store, "Muster Holding AG")
        verein = _org(store, "Verein für Beispielkultur")
        report = compute_all(store)
        assert any({il.a, il.b} == {muster, verein} for il in report.org_interlocks)

    def test_mandate_concentration_counts_orgs(self) -> None:
        store = _graph()
        conc = mandate_concentration(store)
        assert conc[_person(store, "4001")] == 2  # Hans: Muster Holding + Verein
        assert conc[_person(store, "4003")] == 1  # Luca: Muster Holding only

    def test_degree_centrality_of_shared_org(self) -> None:
        store = _graph()
        deg = degree_centrality(store)
        assert deg[_org(store, "Muster Holding AG")] == 2  # Hans + Luca
