from datetime import date

import pytest
from sl_ingestion.parliament import classify_interest_role, map_rows
from sl_ingestion.parliament.mappers import (
    _parse_date,
    map_member_committee,
    map_member_council,
    map_person,
    map_person_interest,
)
from sl_schema import NodeType, Predicate, validate_edge_types


class TestRoleClassification:
    @pytest.mark.parametrize(
        ("role", "expected"),
        [
            ("Verwaltungsratspräsident", Predicate.BOARD_MEMBER_OF),
            ("Vorstandsmitglied", Predicate.BOARD_MEMBER_OF),
            ("Membre du conseil d'administration", Predicate.BOARD_MEMBER_OF),
            ("Mitglied", Predicate.MEMBER_OF),
            ("membre", Predicate.MEMBER_OF),
            ("Berater", Predicate.CONSULTANT_FOR),
            ("Irgendeine unbekannte Rolle", Predicate.HAS_MANDATE_IN),
            (None, Predicate.HAS_MANDATE_IN),
        ],
    )
    def test_classify(self, role: str | None, expected: Predicate) -> None:
        assert classify_interest_role(role) == expected


class TestDateParsing:
    def test_iso(self) -> None:
        assert _parse_date("2019-12-02") == date(2019, 12, 2)

    def test_odata_epoch(self) -> None:
        # /Date(1575244800000)/ == 2019-12-02 UTC
        assert _parse_date("/Date(1575244800000)/") == date(2019, 12, 2)

    def test_empty(self) -> None:
        assert _parse_date(None) is None
        assert _parse_date("") is None


class TestPersonMapper:
    def test_person_entity_has_anchor(self) -> None:
        eo = map_person({"PersonNumber": "4001", "FirstName": "Hans", "LastName": "Muster"})
        assert eo.node.type is NodeType.PERSON
        assert eo.node.source_key == "4001"
        assert eo.node.source_key_scheme == "parliament/PersonNumber"
        assert eo.node.label == "Hans Muster"
        assert eo.confidence > 0.9


class TestEdgeMappers:
    def test_committee_seat(self) -> None:
        edges = map_member_committee(
            {
                "PersonNumber": "4001",
                "CommitteeNumber": "1",
                "CommitteeName": "WAK",
                "Function": "Mitglied",
                "DateJoining": "2019-12-02",
            }
        )
        assert len(edges) == 1
        e = edges[0]
        assert e.predicate is Predicate.SITS_ON_COMMITTEE
        assert e.validity.valid_from == date(2019, 12, 2)
        assert e.attributes["function"] == "Mitglied"

    def test_member_council_emits_three_memberships(self) -> None:
        edges = map_member_council(
            {
                "PersonNumber": "4002",
                "CouncilName": "Ständerat",
                "PartyName": "Musterpartei",
                "ParlGroupName": "Fraktion M",
            }
        )
        targets = {e.object.type for e in edges}
        assert targets == {NodeType.COUNCIL, NodeType.PARTY, NodeType.PARLIAMENTARY_GROUP}
        assert all(e.predicate is Predicate.MEMBER_OF for e in edges)

    def test_interest_board_role(self) -> None:
        edges = map_person_interest(
            {
                "PersonNumber": "4001",
                "Function": "Verwaltungsratspräsident",
                "Description": "Muster Holding AG",
            }
        )
        assert edges[0].predicate is Predicate.BOARD_MEMBER_OF
        assert edges[0].object.type is NodeType.ORGANIZATION
        assert edges[0].attributes["declared_role"] == "Verwaltungsratspräsident"

    def test_interest_without_org_is_skipped(self) -> None:
        assert map_person_interest({"PersonNumber": "4001", "Function": "Mitglied"}) == []


class TestEverythingPassesSchema:
    """Reliability guard: every edge a mapper emits must be a structurally valid edge."""

    def test_all_fixture_edges_valid(self) -> None:
        rows = {
            "MemberCommittee": [
                {"PersonNumber": "1", "CommitteeName": "WAK", "Function": "Mitglied"}
            ],
            "MemberCouncil": [
                {"PersonNumber": "1", "CouncilName": "NR", "PartyName": "P", "ParlGroupName": "G"}
            ],
            "PersonInterest": [
                {"PersonNumber": "1", "Function": "Verwaltungsrat", "Description": "X AG"},
                {"PersonNumber": "1", "Function": "Mitglied", "Description": "Verein Y"},
            ],
        }
        for entity_set, data in rows.items():
            _, edges = map_rows(entity_set, data)
            for e in edges:
                validate_edge_types(e.predicate, e.subject.type, e.object.type)
