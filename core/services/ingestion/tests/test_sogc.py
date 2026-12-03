from datetime import date

from sl_ingestion.sogc import SogcMutation, SogcPerson, map_mutation, parse_publication
from sl_schema import NodeType, Predicate, validate_edge_types


def _mutation() -> SogcMutation:
    return SogcMutation(
        publication_id="HR01-1004567890",
        publication_date=date(2023, 6, 15),
        company_name="Muster Holding AG",
        company_uid="CHE-105.962.823",
        url="https://www.shab.ch/...",
        appointments=[
            SogcPerson(name="Hans Muster", function="Verwaltungsratspräsident"),
            SogcPerson(name="Eva Beispiel", function="Mitglied des Verwaltungsrats"),
        ],
        resignations=[SogcPerson(name="Alt Direktor", function="Direktor")],
    )


class TestMapMutation:
    def test_company_uid_anchor(self) -> None:
        entities, _ = map_mutation(_mutation())
        assert entities[0].node.type is NodeType.COMPANY
        assert entities[0].node.source_key == "CHE-105.962.823"
        assert entities[0].node.source_key_scheme == "zefix/UID"

    def test_appointments_and_resignations(self) -> None:
        _, edges = map_mutation(_mutation())
        assert len(edges) == 3
        appt = next(e for e in edges if e.subject.label == "Hans Muster")
        assert appt.predicate is Predicate.BOARD_MEMBER_OF
        assert appt.validity.valid_from == date(2023, 6, 15)
        assert appt.validity.valid_to is None  # ongoing

        resign = next(e for e in edges if e.subject.label == "Alt Direktor")
        assert resign.validity.valid_to == date(2023, 6, 15)  # tenure closed

    def test_person_is_unanchored_for_probabilistic_resolution(self) -> None:
        _, edges = map_mutation(_mutation())
        assert all(e.subject.source_key is None for e in edges)  # free-text → resolver decides

    def test_all_edges_valid_schema(self) -> None:
        _, edges = map_mutation(_mutation())
        for e in edges:
            validate_edge_types(e.predicate, e.subject.type, e.object.type)

    def test_source_is_sogc(self) -> None:
        entities, edges = map_mutation(_mutation())
        assert entities[0].source_id == "sogc"
        assert edges[0].source_id == "sogc"


class TestParse:
    def test_parse_structured_payload(self) -> None:
        m = parse_publication(
            {
                "id": "HR01-1",
                "date": "2024-01-10",
                "companyName": "Beispiel AG",
                "uid": "CHE-100.000.000",
                "appointments": [{"name": "A B", "function": "Verwaltungsrat"}],
            }
        )
        assert m.company_uid == "CHE-100.000.000"
        assert m.appointments[0].name == "A B"
        _, edges = map_mutation(m)
        assert edges[0].predicate is Predicate.BOARD_MEMBER_OF
