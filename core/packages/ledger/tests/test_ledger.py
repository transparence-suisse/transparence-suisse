from datetime import date

from sl_ledger import InMemoryLedger, ObservationLedger
from sl_provenance import DocumentRef, ExtractionMethod, Observation, ObservedNode
from sl_schema import NodeType, Predicate, ValidityPeriod


def make_obs(
    *,
    person_key: str = "100",
    committee: str = "WAK-N",
    valid_from: date | None = None,
    source_record_id: str = "rec-1",
) -> Observation:
    return Observation(
        source_id="parliament_odata",
        document=DocumentRef.from_content(
            source_id="parliament_odata",
            uri="https://ws.parlament.ch/odata.svc/MemberCommittee",
            content=b"x",
            source_record_id=source_record_id,
        ),
        predicate=Predicate.SITS_ON_COMMITTEE,
        subject=ObservedNode(
            type=NodeType.PERSON,
            label="Hans Muster",
            source_key=person_key,
            source_key_scheme="parliament/PersonNumber",
        ),
        object=ObservedNode(type=NodeType.COMMITTEE, label=committee),
        validity=ValidityPeriod(valid_from=valid_from),
        extraction_method=ExtractionMethod.API_STRUCTURED,
        confidence=0.97,
    )


def test_satisfies_protocol() -> None:
    assert isinstance(InMemoryLedger(), ObservationLedger)


def test_append_is_idempotent_on_content_key() -> None:
    led = InMemoryLedger()
    assert led.append(make_obs()) is True
    # Same fact, different UUID/recorded_at → deduped.
    assert led.append(make_obs()) is False
    assert led.count() == 1


def test_different_validity_is_a_distinct_fact() -> None:
    led = InMemoryLedger()
    led.append(make_obs())
    led.append(make_obs(valid_from=date(2020, 1, 1)))
    assert led.count() == 2


def test_append_many_returns_new_count() -> None:
    led = InMemoryLedger()
    n = led.append_many(
        [make_obs(person_key="1"), make_obs(person_key="1"), make_obs(person_key="2")]
    )
    assert n == 2
    assert led.count() == 2


def test_iter_filters() -> None:
    led = InMemoryLedger()
    led.append(make_obs(person_key="1"))
    led.append(make_obs(person_key="2"))
    assert sum(1 for _ in led.iter_by_source("parliament_odata")) == 2
    assert sum(1 for _ in led.iter_by_predicate(Predicate.SITS_ON_COMMITTEE)) == 2
    assert sum(1 for _ in led.iter_by_predicate(Predicate.BOARD_MEMBER_OF)) == 0


def test_get_roundtrip() -> None:
    led = InMemoryLedger()
    obs = make_obs()
    led.append(obs)
    fetched = led.get(obs.id)
    assert fetched is not None
    assert fetched.subject.source_key == "100"


def test_content_key_is_stable_across_instances() -> None:
    assert make_obs().content_key() == make_obs().content_key()
