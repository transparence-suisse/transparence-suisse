from uuid import UUID, uuid4

from sl_analytics import concentration_report, coverage_report, gini, hhi
from sl_schema import CanonicalEdge, CanonicalEntity, LangString, NodeType, Predicate


class _Store:
    def __init__(self) -> None:
        self.nodes: dict[UUID, CanonicalEntity] = {}
        self.edges: dict[UUID, CanonicalEdge] = {}

    def person(self, name: str, *, politician: bool = True, anchor: bool = False) -> UUID:
        e = CanonicalEntity(
            type=NodeType.PERSON,
            extra_labels=frozenset({NodeType.POLITICIAN}) if politician else frozenset(),
            canonical_name=LangString.of(de=name),
            anchor_scheme="parliament/PersonNumber" if anchor else None,
            anchor_id="1" if anchor else None,
        )
        self.nodes[e.id] = e
        return e.id

    def org(self, name: str, t: NodeType = NodeType.COMPANY, *, uid: bool = False) -> UUID:
        e = CanonicalEntity(
            type=t,
            canonical_name=LangString.of(de=name),
            anchor_scheme="zefix/UID" if uid else None,
            anchor_id="CHE-1" if uid else None,
        )
        self.nodes[e.id] = e
        return e.id

    def board(self, p: UUID, o: UUID) -> None:
        e = CanonicalEdge(
            predicate=Predicate.BOARD_MEMBER_OF, subject_id=p, object_id=o,
            confidence=0.9, observation_ids=(uuid4(),),
        )
        self.edges[e.id] = e


def _scenario() -> _Store:
    s = _Store()
    p0, p1, p2 = s.person("A", anchor=True), s.person("B"), s.person("C")
    bank = s.org("Kantonalbank", uid=True)  # finance, UID-anchored
    ins = s.org("Versicherung B")  # insurance
    verein = s.org("Verein Z", NodeType.ASSOCIATION)  # unknown sector
    s.board(p0, bank)
    s.board(p0, ins)
    s.board(p0, verein)
    s.board(p1, bank)
    _ = p2  # zero mandates
    return s


class TestIndices:
    def test_hhi_bounds(self) -> None:
        assert hhi([10]) == 1.0
        assert round(hhi([1, 1, 1, 1]), 3) == 0.25

    def test_gini(self) -> None:
        assert gini([5, 5, 5]) == 0.0
        assert gini([0, 0, 10]) > 0.5


class TestConcentration:
    def test_report(self) -> None:
        r = concentration_report(_scenario())  # type: ignore[arg-type]
        assert r.politicians == 3
        assert r.mandate_gini.point > 0  # unequal: counts are 3,1,0
        assert r.sector_hhi > 0
        assert "finance" in r.sector_shares


class TestCoverage:
    def test_report(self) -> None:
        r = coverage_report(_scenario())  # type: ignore[arg-type]
        assert r.orgs_total == 3
        assert r.orgs_uid_anchored == 1
        assert r.org_uid_coverage == round(1 / 3, 4)
        assert r.orgs_sector_classified == 2  # bank + versicherung
        assert r.mandates_total == 4
        assert r.mandates_sector_classified == 3  # 3 of 4 mandates go to classified orgs
        assert r.person_anchor_coverage == round(1 / 3, 4)
