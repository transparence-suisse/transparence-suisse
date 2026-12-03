from pathlib import Path

import pytest
from sl_ingestion.parliament import ingest_from_fixtures
from sl_ledger import InMemoryLedger
from sl_provenance import (
    DocumentRef,
    ExtractionMethod,
    Observation,
    ObservedNode,
)
from sl_reconciliation import InMemoryGraphStore, noisy_or, reconcile
from sl_schema import NodeType, Predicate

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "parliament"


def _ledger() -> InMemoryLedger:
    led = InMemoryLedger()
    ingest_from_fixtures(led, FIXTURES)
    return led


class TestNoisyOr:
    def test_corroboration_increases_confidence(self) -> None:
        assert noisy_or([0.9]) == 0.9
        assert noisy_or([0.9, 0.9]) == pytest.approx(0.99, abs=1e-6)
        assert noisy_or([0.5, 0.5, 0.5]) == pytest.approx(0.875, abs=1e-6)


class TestFullPipeline:
    def test_node_and_edge_counts(self) -> None:
        store = InMemoryGraphStore()
        report = reconcile(_ledger(), store)
        # 3 person + 2 committee + 3 org + 2 party + 2 council + 2 parl-group = 14
        assert store.count_nodes() == 14
        # 9 council/party/group memberships + 3 committee seats + 4 interest ties = 16
        assert store.count_edges() == 16
        assert report.dropped_invalid == []

    def test_persons_get_politician_label(self) -> None:
        store = InMemoryGraphStore()
        reconcile(_ledger(), store)
        persons = [n for n in store.nodes.values() if n.type is NodeType.PERSON]
        assert persons
        assert all(NodeType.POLITICIAN in p.extra_labels for p in persons)

    def test_every_node_and_edge_has_provenance(self) -> None:
        """The explainability guarantee: nothing in the graph lacks a source back-reference."""
        store = InMemoryGraphStore()
        reconcile(_ledger(), store)
        assert all(n.observation_ids for n in store.nodes.values())
        assert all(e.observation_ids for e in store.edges.values())

    def test_interest_tie_connects_person_to_org(self) -> None:
        store = InMemoryGraphStore()
        reconcile(_ledger(), store)
        board_edges = [
            e for e in store.edges.values() if e.predicate is Predicate.BOARD_MEMBER_OF
        ]
        assert board_edges
        e = board_edges[0]
        assert store.get_node(e.subject_id).type is NodeType.PERSON
        assert store.get_node(e.object_id).type is NodeType.ORGANIZATION


class TestDeterminism:
    def test_same_ids_across_runs(self) -> None:
        s1, s2 = InMemoryGraphStore(), InMemoryGraphStore()
        reconcile(_ledger(), s1)
        reconcile(_ledger(), s2)
        assert set(s1.nodes) == set(s2.nodes)
        assert set(s1.edges) == set(s2.edges)

    def test_rerun_is_idempotent(self) -> None:
        store = InMemoryGraphStore()
        reconcile(_ledger(), store)
        n1, e1 = store.count_nodes(), store.count_edges()
        reconcile(_ledger(), store)  # second run upserts onto the same ids
        assert (store.count_nodes(), store.count_edges()) == (n1, e1)


class TestInvalidEdgeGuard:
    def test_structurally_invalid_edge_is_dropped(self) -> None:
        led = InMemoryLedger()
        # COMPANY -SITS_ON_COMMITTEE-> COMMITTEE is invalid (subject must be PERSON).
        led.append(
            Observation(
                source_id="zefix_rest",
                document=DocumentRef.from_content(
                    source_id="zefix_rest", uri="https://x", content=b"x"
                ),
                predicate=Predicate.SITS_ON_COMMITTEE,
                subject=ObservedNode(type=NodeType.COMPANY, label="Muster AG"),
                object=ObservedNode(type=NodeType.COMMITTEE, label="WAK"),
                extraction_method=ExtractionMethod.API_STRUCTURED,
                confidence=0.9,
            )
        )
        store = InMemoryGraphStore()
        report = reconcile(led, store)
        assert store.count_edges() == 0
        assert report.dropped_invalid  # the bad edge was reported, not written
