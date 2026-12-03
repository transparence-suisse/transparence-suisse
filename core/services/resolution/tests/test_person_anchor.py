from datetime import date

from sl_ledger import InMemoryLedger
from sl_provenance import DocumentRef, ExtractionMethod, ObservedNode, Observation
from sl_resolution import EntityResolver
from sl_resolution.person_anchor import (
    PN_SCHEME,
    PersonDirectory,
    anchor_label_only_persons,
    apply_person_anchors,
)
from sl_schema import NodeType, Predicate, ValidityPeriod

SRC = "internet_archive"


def _obs(label: str, org: str, first: date | None, last: date | None, n: int = 0) -> Observation:
    return Observation(
        source_id=SRC,
        document=DocumentRef.from_content(
            source_id=SRC, uri="x", content=f"{label}{org}{n}".encode(), source_record_id=f"{label}|{org}"
        ),
        predicate=Predicate.SPONSORS_ACCESS_FOR,
        subject=ObservedNode(type=NodeType.PERSON, label=label),
        object=ObservedNode(type=NodeType.ORGANIZATION, label=org),
        validity=ValidityPeriod(valid_from=first, valid_to=last),
        extraction_method=ExtractionMethod.RULE_BASED,
        confidence=0.7,
    )


def _directory() -> PersonDirectory:
    return PersonDirectory.build(
        politicians=[
            {"person_number": 3880, "full_name": "Andrea Martina Geissbühler"},
            {"person_number": 4123, "full_name": "Ursula Schneider Schüttel"},
            {"person_number": 10, "full_name": "Hans Meier"},
            {"person_number": 11, "full_name": "Meier Hans"},  # homonym with a different number
            {"person_number": 12, "full_name": "Nico Nodata"},
        ],
        party_history=[
            {"person_number": 3880, "from": "2015-12-07", "to": "2023-11-30"},
            {"person_number": 4123, "from": "2019-12-02", "to": None},
            {"person_number": 10, "from": "2000-01-01", "to": None},
            {"person_number": 11, "from": "2000-01-01", "to": None},
        ],
        committee_history=[],
        wikidata_spine={"3880": {"wikidata_qid": "Q1"}},
    )


def _ledger(*obs: Observation) -> InMemoryLedger:
    led = InMemoryLedger()
    led.append_many(obs)
    return led


def test_order_insensitive_exact_name_with_period_overlap_anchors() -> None:
    led = _ledger(
        _obs("Geissbühler Andrea Martina", "Org A", date(2017, 2, 15), date(2020, 1, 1)),
        _obs("Schneider Schüttel Ursula", "Org B", date(2020, 1, 1), date(2024, 1, 1)),
    )
    res = anchor_label_only_persons(led, _directory())
    assert res.anchors["Geissbühler Andrea Martina"].person_number == "3880"
    assert "wikidata Q1" in res.anchors["Geissbühler Andrea Martina"].evidence
    assert res.anchors["Schneider Schüttel Ursula"].person_number == "4123"
    assert not res.unresolved


def test_unresolved_reasons_are_counted_never_guessed() -> None:
    led = _ledger(
        _obs("Meier Hans", "O", date(2020, 1, 1), date(2021, 1, 1)),  # two PersonNumbers
        _obs("Nodata Nico", "O", date(2020, 1, 1), date(2021, 1, 1)),  # no seat history
        _obs("Geissbühler Andrea Martina", "O", date(2024, 6, 1), date(2025, 1, 1)),  # after term
        _obs("Unknown Person", "O", date(2020, 1, 1), date(2021, 1, 1)),
        _obs("Geissbuhler Andrea", "O", date(2020, 1, 1), date(2021, 1, 1)),  # partial name
    )
    res = anchor_label_only_persons(led, _directory())
    assert res.anchors == {}
    assert res.unresolved["Meier Hans"] == "ambiguous_name"
    assert res.unresolved["Nodata Nico"] == "no_period_evidence"
    assert res.unresolved["Geissbühler Andrea Martina"] == "period_mismatch"
    assert res.unresolved["Unknown Person"] == "no_name_match"
    assert res.unresolved["Geissbuhler Andrea"] == "no_name_match"  # no fuzzy guess
    assert res.observations_unresolved() == 5


def test_every_observation_of_a_label_must_overlap() -> None:
    led = _ledger(
        _obs("Geissbühler Andrea Martina", "A", date(2017, 1, 1), date(2018, 1, 1)),
        _obs("Geissbühler Andrea Martina", "B", date(2025, 1, 1), date(2026, 1, 1), n=1),
    )
    res = anchor_label_only_persons(led, _directory())
    assert res.unresolved["Geissbühler Andrea Martina"] == "period_mismatch"


def test_apply_rewrites_subject_and_resolver_merges_with_anchored_person() -> None:
    led = _ledger(_obs("Geissbühler Andrea Martina", "Org A", date(2017, 2, 15), date(2020, 1, 1)))
    res = anchor_label_only_persons(led, _directory())
    anchored = apply_person_anchors(led, res.anchors, source_id=SRC)
    (o,) = list(anchored.iter_all())
    assert (o.subject.source_key_scheme, o.subject.source_key) == (PN_SCHEME, "3880")
    # the original ledger is untouched
    assert next(iter(led.iter_all())).subject.source_key is None
    clusters = EntityResolver().resolve(anchored).clusters
    persons = [c for c in clusters if c.type is NodeType.PERSON]
    assert [(c.anchor_scheme, c.anchor_id) for c in persons] == [(PN_SCHEME, "3880")]


FORMER = [
    {"person_number": 900, "name": "Fridez Pierre-Alain", "first_name": "Pierre-Alain", "last_name": "Fridez",
     "from": "2011-12-05", "to": "2023-11-30"},
    {"person_number": 901, "name": "Meyer Eva", "first_name": "Eva", "last_name": "Meyer",
     "from": "2000-01-01", "to": "2010-01-01"},
    {"person_number": 902, "name": "Meyer Eva", "first_name": "Eva", "last_name": "Meyer",
     "from": "2015-01-01", "to": None},
]


def test_former_members_supply_names_and_periods() -> None:
    d = PersonDirectory.build(former_members=FORMER)
    led = _ledger(
        _obs("Fridez Pierre-Alain", "O", date(2017, 1, 1), date(2019, 1, 1)),
        _obs("Pierre-Alain Fridez", "O2", date(2018, 1, 1), date(2020, 1, 1), n=1),
        _obs("Meyer Eva", "O", date(2017, 1, 1), date(2019, 1, 1)),  # two PersonNumbers
    )
    res = anchor_label_only_persons(led, d)
    assert res.anchors["Fridez Pierre-Alain"].person_number == "900"
    assert res.anchors["Pierre-Alain Fridez"].person_number == "900"
    assert res.unresolved == {"Meyer Eva": "ambiguous_name"}


def test_former_member_outside_term_stays_label_only() -> None:
    d = PersonDirectory.build(former_members=FORMER)
    led = _ledger(_obs("Fridez Pierre-Alain", "O", date(2024, 6, 1), date(2025, 1, 1)))
    assert anchor_label_only_persons(led, d).unresolved == {"Fridez Pierre-Alain": "period_mismatch"}
