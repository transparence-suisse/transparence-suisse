from datetime import date

import pytest
from sl_ingestion.parliament import classify_vote_decision, map_rows
from sl_ingestion.parliament.mappers import map_vote, map_voting
from sl_schema import NodeType, Predicate, validate_edge_types


class TestDecision:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Ja", Predicate.VOTED_FOR),
            ("Oui", Predicate.VOTED_FOR),
            ("Nein", Predicate.VOTED_AGAINST),
            ("Non", Predicate.VOTED_AGAINST),
            ("Enthaltung", None),
            ("Hat nicht teilgenommen", None),
            (None, None),
        ],
    )
    def test_classify(self, text: str | None, expected: Predicate | None) -> None:
        assert classify_vote_decision(text) == expected


class TestVoteMappers:
    def test_vote_entity_anchored(self) -> None:
        eo = map_vote({"IdVote": "30421", "Subject": "Gesamtabstimmung", "VoteEnd": "2024-03-15"})
        assert eo.node.type is NodeType.PARLIAMENTARY_VOTE
        assert eo.node.source_key == "30421"
        assert eo.validity.valid_from == date(2024, 3, 15)

    def test_voting_for(self) -> None:
        edges = map_voting(
            {"PersonNumber": "491", "IdVote": "30421", "Subject": "X", "DecisionText": "Ja",
             "VoteEnd": "2024-03-15"}
        )
        assert len(edges) == 1
        assert edges[0].predicate is Predicate.VOTED_FOR
        assert edges[0].object.type is NodeType.PARLIAMENTARY_VOTE
        validate_edge_types(edges[0].predicate, edges[0].subject.type, edges[0].object.type)

    def test_abstention_skipped(self) -> None:
        assert map_voting({"PersonNumber": "1", "IdVote": "1", "DecisionText": "Enthaltung"}) == []


class TestHistory:
    def test_history_rows_have_closed_validity(self) -> None:
        rows = [
            {
                "PersonNumber": "100",
                "LastName": "Alt",
                "CouncilName": "Nationalrat",
                "PartyName": "Altpartei",
                "DateJoining": "1999-12-06",
                "DateLeaving": "2011-12-04",
            }
        ]
        entities, edges = map_rows("MemberCouncilHistory", rows)
        assert entities  # person entity observation produced
        council_edge = next(e for e in edges if e.object.type is NodeType.COUNCIL)
        assert council_edge.validity.valid_from == date(1999, 12, 6)
        assert council_edge.validity.valid_to == date(2011, 12, 4)  # closed → historical
