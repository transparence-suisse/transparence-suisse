from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sl_schema import (
    Bitemporal,
    CanonicalEdge,
    CanonicalEntity,
    Lang,
    LangString,
    NodeType,
    Predicate,
    RelationshipMode,
    ValidityPeriod,
    edge_is_allowed,
    validate_edge_types,
)


class TestVocabSignatures:
    def test_board_member_person_to_company_allowed(self) -> None:
        assert edge_is_allowed(Predicate.BOARD_MEMBER_OF, NodeType.PERSON, NodeType.COMPANY)

    def test_board_member_company_to_company_rejected(self) -> None:
        assert not edge_is_allowed(Predicate.BOARD_MEMBER_OF, NodeType.COMPANY, NodeType.COMPANY)

    def test_validate_raises_on_invalid(self) -> None:
        with pytest.raises(ValueError, match="Invalid edge"):
            validate_edge_types(Predicate.SITS_ON_COMMITTEE, NodeType.COMPANY, NodeType.COMMITTEE)

    def test_associated_with_is_permissive(self) -> None:
        assert edge_is_allowed(Predicate.ASSOCIATED_WITH, NodeType.MEDIA_SOURCE, NodeType.ADDRESS)

    def test_vote_edges_target_vote_node(self) -> None:
        assert edge_is_allowed(Predicate.VOTED_FOR, NodeType.PERSON, NodeType.PARLIAMENTARY_VOTE)
        assert not edge_is_allowed(Predicate.VOTED_FOR, NodeType.PERSON, NodeType.COMPANY)


class TestLangString:
    def test_preferred_falls_back(self) -> None:
        ls = LangString.of(fr="Association suisse")
        assert ls.preferred(Lang.DE) == "Association suisse"  # falls back, no DE

    def test_preferred_prefers_requested(self) -> None:
        ls = LangString.of(de="Verein", fr="Association")
        assert ls.preferred(Lang.FR) == "Association"

    def test_empty(self) -> None:
        assert LangString().is_empty()


class TestValidity:
    def test_rejects_inverted_period(self) -> None:
        with pytest.raises(ValidationError):
            ValidityPeriod(valid_from=date(2020, 1, 1), valid_to=date(2019, 1, 1))

    def test_open_periods_overlap(self) -> None:
        a = ValidityPeriod(valid_from=date(2010, 1, 1))
        b = ValidityPeriod(valid_to=date(2015, 1, 1))
        assert a.overlaps(b)

    def test_disjoint_periods_do_not_overlap(self) -> None:
        a = ValidityPeriod(valid_from=date(2000, 1, 1), valid_to=date(2005, 1, 1))
        b = ValidityPeriod(valid_from=date(2006, 1, 1), valid_to=date(2010, 1, 1))
        assert not a.overlaps(b)

    def test_is_current(self) -> None:
        assert ValidityPeriod(valid_from=date(2000, 1, 1)).is_current(on=date(2024, 1, 1))
        assert not ValidityPeriod(valid_to=date(2001, 1, 1)).is_current(on=date(2024, 1, 1))


class TestCanonicalModels:
    def test_entity_labels_include_extra(self) -> None:
        e = CanonicalEntity(
            type=NodeType.PERSON,
            extra_labels=frozenset({NodeType.POLITICIAN}),
            canonical_name=LangString.of(de="Hans Muster"),
        )
        assert e.labels == frozenset({NodeType.PERSON, NodeType.POLITICIAN})

    def test_anchor_must_be_paired(self) -> None:
        with pytest.raises(ValidationError):
            CanonicalEntity(
                type=NodeType.COMPANY,
                canonical_name=LangString.of(de="Muster AG"),
                anchor_scheme="UID",
            )

    def test_observed_edge_requires_observation(self) -> None:
        with pytest.raises(ValidationError):
            CanonicalEdge(
                predicate=Predicate.BOARD_MEMBER_OF,
                subject_id=uuid4(),
                object_id=uuid4(),
                confidence=0.9,
                mode=RelationshipMode.OBSERVED,
            )

    def test_inferred_edge_requires_method(self) -> None:
        with pytest.raises(ValidationError):
            CanonicalEdge(
                predicate=Predicate.ASSOCIATED_WITH,
                subject_id=uuid4(),
                object_id=uuid4(),
                confidence=0.5,
                mode=RelationshipMode.INFERRED,
            )

    def test_valid_observed_edge(self) -> None:
        edge = CanonicalEdge(
            predicate=Predicate.BOARD_MEMBER_OF,
            subject_id=uuid4(),
            object_id=uuid4(),
            confidence=0.95,
            observation_ids=(uuid4(),),
            temporal=Bitemporal(),
        )
        assert edge.confidence == 0.95

    def test_no_self_loops(self) -> None:
        node = uuid4()
        with pytest.raises(ValidationError):
            CanonicalEdge(
                predicate=Predicate.ASSOCIATED_WITH,
                subject_id=node,
                object_id=node,
                confidence=0.5,
                observation_ids=(uuid4(),),
            )

    def test_confidence_bounds_enforced(self) -> None:
        with pytest.raises(ValidationError):
            CanonicalEntity(
                type=NodeType.PERSON,
                canonical_name=LangString.of(de="X"),
                confidence=1.5,
            )
