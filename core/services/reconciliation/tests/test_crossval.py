"""Multi-source cross-validation: corroboration count + conflict surfacing."""

from datetime import date

from sl_ledger import InMemoryLedger
from sl_provenance import DocumentRef, ExtractionMethod, Observation, ObservedNode
from sl_reconciliation import InMemoryGraphStore, reconcile
from sl_schema import NodeType, Predicate, ValidityPeriod


def _person() -> ObservedNode:
    return ObservedNode(
        type=NodeType.PERSON,
        label="Hans Muster",
        source_key="4001",
        source_key_scheme="parliament/PersonNumber",
    )


def _board_obs(source: str, *, conf: float) -> Observation:
    return Observation(
        source_id=source,
        document=DocumentRef.from_content(source_id=source, uri=f"https://{source}", content=b"x"),
        predicate=Predicate.BOARD_MEMBER_OF,
        subject=_person(),
        object=ObservedNode(type=NodeType.ORGANIZATION, label="Muster Holding"),
        validity=ValidityPeriod(valid_from=date(2020, 1, 1)),
        extraction_method=ExtractionMethod.API_STRUCTURED,
        confidence=conf,
    )


def test_two_sources_corroborate_one_edge() -> None:
    led = InMemoryLedger()
    led.append(_board_obs("parliament_odata", conf=0.9))
    led.append(_board_obs("lobbywatch", conf=0.85))  # same fact, different source
    store = InMemoryGraphStore()
    reconcile(led, store)

    board = next(e for e in store.edges.values() if e.predicate is Predicate.BOARD_MEMBER_OF)
    assert board.attributes["corroboration"] == "2"
    assert board.attributes["sources"] == "lobbywatch,parliament_odata"
    # noisy-OR: corroborated confidence exceeds either single source
    assert board.confidence > 0.9


def test_contradiction_is_surfaced() -> None:
    led = InMemoryLedger()
    vote = ObservedNode(type=NodeType.PARLIAMENTARY_VOTE, label="Vote 2024-123")
    for source, predicate in (
        ("parliament_odata", Predicate.VOTED_FOR),
        ("lobbywatch", Predicate.VOTED_AGAINST),
    ):
        led.append(
            Observation(
                source_id=source,
                document=DocumentRef.from_content(
                    source_id=source, uri=f"https://{source}", content=b"v"
                ),
                predicate=predicate,
                subject=_person(),
                object=vote,
                extraction_method=ExtractionMethod.API_STRUCTURED,
                confidence=0.9,
            )
        )
    store = InMemoryGraphStore()
    report = reconcile(led, store)
    assert any("VOTED_FOR/VOTED_AGAINST" in c for c in report.conflicts)


def test_single_source_corroboration_is_one() -> None:
    led = InMemoryLedger()
    led.append(_board_obs("parliament_odata", conf=0.9))
    store = InMemoryGraphStore()
    reconcile(led, store)
    board = next(e for e in store.edges.values() if e.predicate is Predicate.BOARD_MEMBER_OF)
    assert board.attributes["corroboration"] == "1"
