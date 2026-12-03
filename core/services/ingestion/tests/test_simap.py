from datetime import date

from sl_ingestion.simap import SimapAward, map_award, parse_award
from sl_schema import NodeType, Predicate, validate_edge_types


def _award() -> SimapAward:
    return SimapAward(
        publication_id="1234567",
        award_date=date(2024, 5, 1),
        contract_title="IT services framework",
        agency_name="Bundesamt für Informatik",
        supplier_name="Muster IT AG",
        supplier_uid="CHE-123.456.789",
        amount=2_500_000.0,
        url="https://www.simap.ch/...",
    )


class TestMapAward:
    def test_entities(self) -> None:
        entities, _ = map_award(_award())
        types = {e.node.type for e in entities}
        assert types == {NodeType.AGENCY, NodeType.PROCUREMENT_CONTRACT, NodeType.COMPANY}

    def test_supplier_uid_anchored(self) -> None:
        entities, _ = map_award(_award())
        supplier = next(e for e in entities if e.node.type is NodeType.COMPANY)
        assert supplier.node.source_key == "CHE-123.456.789"
        assert supplier.node.source_key_scheme == "zefix/UID"

    def test_received_contract_edge(self) -> None:
        _, edges = map_award(_award())
        rc = next(e for e in edges if e.predicate is Predicate.RECEIVED_CONTRACT)
        assert rc.subject.type is NodeType.COMPANY
        assert rc.object.type is NodeType.PROCUREMENT_CONTRACT
        assert rc.validity.valid_from == date(2024, 5, 1)
        assert rc.attributes["amount"] == "2500000.0"

    def test_all_edges_valid_schema(self) -> None:
        _, edges = map_award(_award())
        for e in edges:
            validate_edge_types(e.predicate, e.subject.type, e.object.type)

    def test_source_is_simap(self) -> None:
        entities, edges = map_award(_award())
        assert entities[0].source_id == "simap"
        assert all(e.source_id == "simap" for e in edges)


def test_parse_structured_payload() -> None:
    a = parse_award(
        {
            "id": "999",
            "date": "2023-11-20",
            "title": "Road maintenance",
            "agency": "Kanton Bern",
            "supplier": "Bau AG",
            "supplierUid": "CHE-000.111.222",
            "amount": 1000.0,
        }
    )
    assert a.supplier_uid == "CHE-000.111.222"
    _, edges = map_award(a)
    assert any(e.predicate is Predicate.RECEIVED_CONTRACT for e in edges)
