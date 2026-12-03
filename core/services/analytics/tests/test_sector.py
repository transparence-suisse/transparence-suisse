from uuid import uuid4

from sl_analytics import Sector, classify_sector, sector_exposure
from sl_schema import (
    CanonicalEdge,
    CanonicalEntity,
    LangString,
    NodeType,
    Predicate,
)


class TestClassify:
    def test_known_sectors(self) -> None:
        assert classify_sector("Schweizerische Bankiervereinigung") is Sector.FINANCE
        assert classify_sector("Groupe Mutuel Assurances") is Sector.INSURANCE
        assert classify_sector("Bauernverband") is Sector.AGRICULTURE
        assert classify_sector("economiesuisse") is Sector.BUSINESS_ASSOCIATION
        assert classify_sector("Schweizerischer Gewerkschaftsbund") is Sector.LABOUR
        assert classify_sector("Spital Zürich") is Sector.HEALTH

    def test_unknown_is_none(self) -> None:
        assert classify_sector("Verein für Beispielkultur") is None


class _Store:
    def __init__(self) -> None:
        self.nodes: dict = {}
        self.edges: dict = {}


def _entity(t: NodeType, name: str) -> CanonicalEntity:
    return CanonicalEntity(id=uuid4(), type=t, canonical_name=LangString.of(de=name))


def _edge(pred: Predicate, s, o) -> CanonicalEdge:
    return CanonicalEdge(
        id=uuid4(),
        predicate=pred,
        subject_id=s,
        object_id=o,
        confidence=0.9,
        observation_ids=(uuid4(),),
    )


class TestSectorExposure:
    def test_person_and_committee_exposure(self) -> None:
        store = _Store()
        person = _entity(NodeType.PERSON, "Hans Muster")
        bank = _entity(NodeType.COMPANY, "Kantonalbank")
        committee = _entity(NodeType.COMMITTEE, "WAK")
        for e in (person, bank, committee):
            store.nodes[e.id] = e
        b1 = _edge(Predicate.BOARD_MEMBER_OF, person.id, bank.id)
        c1 = _edge(Predicate.SITS_ON_COMMITTEE, person.id, committee.id)
        store.edges = {b1.id: b1, c1.id: c1}

        report = sector_exposure(store)  # type: ignore[arg-type]
        assert report.org_sector[bank.id] == Sector.FINANCE.value
        assert report.person_exposure[person.id]["finance"] == 1
        # committee inherits its members' sector exposure (committee–industry overlap)
        assert report.committee_sectors[committee.id]["finance"] == 1
        assert report.mode == "DERIVED"
