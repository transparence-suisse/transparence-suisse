"""Lock in the REAL ws.parlament.ch field semantics (verified against the live API 2026-05).

These guard against silent drift between our mappers and the actual OData schema — the exact
gap that made the first version only work on fixtures.
"""

from sl_ingestion.parliament import (
    classify_interest_predicate,
    classify_org_type,
)
from sl_ingestion.parliament.mappers import (
    classify_business_role,
    map_business_role,
    map_member_committee,
    map_person,
    map_person_interest,
    occupation_attrs,
)
from sl_ingestion.parliament.pipeline import _pick_occupations
from sl_schema import NodeType, Predicate, validate_edge_types


class TestBusinessRole:
    """BusinessRole → authorship edges (verified against the live API 2026-05)."""

    def test_role_classification(self) -> None:
        assert classify_business_role("Urheber(-in)") is Predicate.AUTHORED
        assert classify_business_role("Mitunterzeichner(-in)") is Predicate.CO_SIGNED
        assert classify_business_role("Sprecher(-in)") is None  # non-authorship roles skipped

    def test_maps_member_to_business_with_valid_edge(self) -> None:
        row = {
            "Language": "DE", "RoleName": "Urheber(-in)", "MemberCouncilNumber": 491,
            "BusinessNumber": "20243456", "BusinessShortNumber": "24.3456",
            "BusinessTitle": "Test motion", "BusinessTypeName": "Motion",
            "BusinessSubmissionDate": "/Date(1704067200000)/",
        }
        obs = map_business_role(row)
        assert len(obs) == 1
        o = obs[0]
        assert o.predicate is Predicate.AUTHORED
        assert o.subject.source_key == "491"
        assert o.object.type is NodeType.PARLIAMENTARY_BUSINESS
        assert o.object.attributes["business_type"] == "Motion"
        validate_edge_types(o.predicate, o.subject.type, o.object.type)  # must not raise

    def test_group_or_committee_role_skipped(self) -> None:
        # A role held by a parliamentary group (no MemberCouncilNumber) is not person authorship.
        row = {"Language": "DE", "RoleName": "Urheber(-in)", "ParlGroupNumber": 2,
               "BusinessNumber": "20243456", "BusinessTitle": "x"}
        assert map_business_role(row) == []


class TestOccupationEnrichment:
    """PersonOccupation → profession attributes folded onto the person (verified live 2026-05)."""

    def test_occupation_attrs_extracts_real_fields(self) -> None:
        row = {"OccupationName": "Finanzberater/in", "Employer": "Indépendant", "JobTitle": None}
        assert occupation_attrs(row) == {
            "occupation": "Finanzberater/in",
            "employer": "Indépendant",
        }

    def test_pick_prefers_current_then_latest(self) -> None:
        rows = [
            {"PersonNumber": 5, "OccupationName": "Old job", "StartDate": "/Date(1)/",
             "EndDate": "/Date(2)/"},
            {"PersonNumber": 5, "OccupationName": "Current", "StartDate": "/Date(3)/",
             "EndDate": None},
        ]
        assert _pick_occupations(rows)["5"]["occupation"] == "Current"

    def test_admin_fields_fold_onto_person(self) -> None:
        row = {
            "PersonNumber": 491, "FirstName": "Pierre-Yves", "LastName": "Maillard",
            "Language": "DE", "PlaceOfBirthCity": "Lausanne", "Citizenship": "Ursy (FR)",
            "MilitaryRankText": "-",  # placeholder → must be dropped
        }
        node = map_person(row, extra={"occupation": "Präsident/in"}).node
        assert node.attributes["birth_place_city"] == "Lausanne"
        assert node.attributes["citizenship"] == "Ursy (FR)"
        assert node.attributes["occupation"] == "Präsident/in"
        assert "military_rank" not in node.attributes  # "-" filtered as empty


class TestOrgFormClassification:
    """InterestTypeText (legal form) → organisation subtype."""

    def test_verein_is_association(self) -> None:
        assert classify_org_type("Verein") is NodeType.ASSOCIATION

    def test_stiftung_is_foundation(self) -> None:
        assert classify_org_type("Stiftung") is NodeType.FOUNDATION
        assert classify_org_type("Öffentlich-rechtliche Stiftung") is NodeType.FOUNDATION

    def test_company_forms(self) -> None:
        assert classify_org_type("Aktiengesellschaft") is NodeType.COMPANY
        assert classify_org_type("Gesellschaft mit beschränkter Haftung") is NodeType.COMPANY
        assert classify_org_type("Genossenschaft") is NodeType.COMPANY

    def test_public_law_body_is_agency(self) -> None:
        assert classify_org_type("Körperschaft des öffentlichen Rechts") is NodeType.AGENCY
        assert classify_org_type("Öffentlich-rechtliche Anstalt") is NodeType.AGENCY

    def test_unknown_stays_organization(self) -> None:
        assert classify_org_type(None) is NodeType.ORGANIZATION
        assert classify_org_type("Keine Angaben") is NodeType.ORGANIZATION


class TestBodyPredicate:
    """OrganizationTypeText (governing body) → predicate, preferred over free-text role."""

    def test_board_bodies(self) -> None:
        for body in ("Verwaltungsrat", "Stiftungsrat", "Vorstand", "Geschäftsleitung"):
            assert classify_interest_predicate("Mitglied", body) is Predicate.BOARD_MEMBER_OF

    def test_advisory_body(self) -> None:
        assert classify_interest_predicate("Mitglied", "Beirat") is Predicate.CONSULTANT_FOR

    def test_falls_back_to_role_when_no_body(self) -> None:
        assert classify_interest_predicate("Mitglied", "Keine Angaben") is Predicate.MEMBER_OF
        assert classify_interest_predicate("Mitglied", None) is Predicate.MEMBER_OF


class TestRealInterestRow:
    """A row shaped exactly like the live PersonInterest response."""

    def test_maps_real_fields(self) -> None:
        row = {
            "Language": "DE",
            "PersonNumber": "491",
            "FirstName": "Pierre-Yves",
            "LastName": "Maillard",
            "InterestName": "Zürcher Sprachheilschule, Unterägeri",
            "FunctionInAgencyText": "Mitglied",
            "OrganizationTypeText": "Stiftungsrat",
            "InterestTypeText": "Stiftung",
            "Paid": False,
            "Agency": "F",
        }
        edges = map_person_interest(row)
        assert len(edges) == 1
        e = edges[0]
        assert e.object.label == "Zürcher Sprachheilschule, Unterägeri"
        assert e.object.type is NodeType.FOUNDATION  # from InterestTypeText
        assert e.predicate is Predicate.BOARD_MEMBER_OF  # Stiftungsrat body
        assert e.subject.source_key == "491"
        assert e.attributes["legal_form"] == "Stiftung"
        assert e.attributes["body"] == "Stiftungsrat"
        assert e.attributes["declared_role"] == "Mitglied"
        assert e.attributes["paid"] == "False"

    def test_aktiengesellschaft_advisory(self) -> None:
        row = {
            "PersonNumber": "1",
            "InterestName": "Medical Advisory Board Saipient",
            "FunctionInAgencyText": "Beirat",
            "OrganizationTypeText": "Beirat",
            "InterestTypeText": "Aktiengesellschaft",
        }
        e = map_person_interest(row)[0]
        assert e.object.type is NodeType.COMPANY
        assert e.predicate is Predicate.CONSULTANT_FOR


class TestRealCommitteeFunction:
    def test_committee_function_name_field(self) -> None:
        row = {
            "PersonNumber": "491",
            "CommitteeNumber": "9",
            "CommitteeName": "Staatspolitische Kommission Ständerat",
            "CommitteeFunctionName": "Mitglied",
        }
        e = map_member_committee(row)[0]
        assert e.predicate is Predicate.SITS_ON_COMMITTEE
        assert e.attributes["function"] == "Mitglied"
