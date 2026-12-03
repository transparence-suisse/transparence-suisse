from pathlib import Path

from sl_ingestion.parliament import ingest_from_fixtures
from sl_ledger import InMemoryLedger

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "parliament"


def test_fixtures_exist() -> None:
    assert FIXTURES.is_dir(), f"missing fixtures at {FIXTURES}"


def test_ingest_loads_entities_and_edges() -> None:
    ledger = InMemoryLedger()
    report = ingest_from_fixtures(ledger, FIXTURES)

    # 3 persons (MemberCouncil) + 2 committees = 5 entity observations.
    assert ledger.count_entities() == 5
    # MemberCouncil: 3 members × 3 memberships = 9; MemberCommittee: 3; PersonInterest: 4 → 16.
    assert ledger.count() == 16
    assert report.relationship_observations_new == 16
    assert report.entity_observations_new == 5


def test_ingest_is_idempotent() -> None:
    ledger = InMemoryLedger()
    ingest_from_fixtures(ledger, FIXTURES)
    first = ledger.count()
    # Re-running must add nothing (content_key dedup).
    second = ingest_from_fixtures(ledger, FIXTURES)
    assert ledger.count() == first
    assert second.relationship_observations_new == 0
    assert second.entity_observations_new == 0


def test_person_links_committee_and_org() -> None:
    """The same PersonNumber must appear across council, committee, and interest edges —
    this is what makes the graph connect."""
    from sl_schema import Predicate

    ledger = InMemoryLedger()
    ingest_from_fixtures(ledger, FIXTURES)

    def is_hans(o) -> bool:  # type: ignore[no-untyped-def]
        return (
            o.subject.source_key == "4001"
            and o.subject.source_key_scheme == "parliament/PersonNumber"
        )

    predicates = {o.predicate for o in ledger.iter_all() if is_hans(o)}
    assert Predicate.SITS_ON_COMMITTEE in predicates
    assert Predicate.MEMBER_OF in predicates
    assert Predicate.BOARD_MEMBER_OF in predicates  # from the VR-Präsident interest tie
