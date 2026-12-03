from datetime import date
from uuid import UUID, uuid4

from sl_api.network_metrics import (
    compute_bridges,
    compute_ego,
    compute_interlock_matrix,
    compute_tenure,
)
from sl_reconciliation import InMemoryGraphStore
from sl_schema import (
    Bitemporal,
    CanonicalEdge,
    CanonicalEntity,
    LangString,
    NodeType,
    Predicate,
    ValidityPeriod,
)


def _store() -> tuple[InMemoryGraphStore, dict[str, UUID]]:
    s = InMemoryGraphStore()
    ids: dict[str, UUID] = {}

    def node(key: str, t: NodeType, name: str) -> UUID:
        e = CanonicalEntity(type=t, canonical_name=LangString.of(de=name))
        s.nodes[e.id] = e
        ids[key] = e.id
        return e.id

    def edge(pred: Predicate, a: UUID, b: UUID) -> None:
        e = CanonicalEdge(
            predicate=pred, subject_id=a, object_id=b, confidence=0.9, observation_ids=(uuid4(),)
        )
        s.edges[e.id] = e

    pa = node("PA", NodeType.PARTY, "Party A")
    pb = node("PB", NodeType.PARTY, "Party B")
    for k in ("p0", "p1", "p2"):
        node(k, NodeType.PERSON, k)
        edge(Predicate.MEMBER_OF, ids[k], pa)
    for k in ("p3", "p4"):
        node(k, NodeType.PERSON, k)
        edge(Predicate.MEMBER_OF, ids[k], pb)
    cross = node("CROSS", NodeType.ASSOCIATION, "Cross-party Verband")
    partisan = node("PARTISAN", NodeType.ASSOCIATION, "Party A Foundation")
    edge(Predicate.BOARD_MEMBER_OF, ids["p0"], cross)
    edge(Predicate.BOARD_MEMBER_OF, ids["p3"], cross)  # A + B → cross-party
    edge(Predicate.BOARD_MEMBER_OF, ids["p0"], partisan)
    edge(Predicate.BOARD_MEMBER_OF, ids["p1"], partisan)  # A + A → partisan
    return s, ids


class TestBridges:
    def test_cross_party_org_has_higher_lift(self) -> None:
        store, _ = _store()
        bridges = {b["name"]: b for b in compute_bridges(store, min_mps=2)}
        assert bridges["Cross-party Verband"]["n_parties"] == 2
        assert bridges["Party A Foundation"]["n_parties"] == 1
        assert bridges["Cross-party Verband"]["lift"] > bridges["Party A Foundation"]["lift"]
        assert bridges["Cross-party Verband"]["lift"] > 1.0  # reaches across more than chance

    def test_singletons_excluded(self) -> None:
        store, _ = _store()
        # every org here has 2 members; raising the floor drops them all
        assert compute_bridges(store, min_mps=3) == []


class TestEgo:
    def test_bipartite_neighbourhood(self) -> None:
        store, ids = _store()
        ego = compute_ego(store, str(ids["p0"]))
        assert ego["focal"]["name"] == "p0"
        org_names = {o["name"] for o in ego["orgs"]}
        assert org_names == {"Cross-party Verband", "Party A Foundation"}
        reached = {p["name"] for p in ego["people"]}
        assert reached == {"p1", "p3"}  # reachable through shared boards, focal excluded

    def test_trivial_hubs_excluded(self) -> None:
        store, ids = _store()
        ego = compute_ego(store, str(ids["p0"]))
        # party memberships must NOT appear as bridging orgs
        assert all(o["type"] != "PARTY" for o in ego["orgs"])


class TestMatrix:
    def test_matrix_nodes_and_symmetric_cells(self) -> None:
        store, _ = _store()
        m = compute_interlock_matrix(store)
        # p0 shares with p1 (partisan) and p3 (cross) → 3 MPs in the interlock graph.
        assert len(m["nodes"]) == 3
        assert all("community" in n for n in m["nodes"])
        # cells are symmetric (i,j) and (j,i)
        pairs = {(c["i"], c["j"]) for c in m["cells"]}
        assert all((j, i) in pairs for (i, j) in pairs)
        assert m["cells"]  # non-empty

    def test_empty_when_no_interlocks(self) -> None:
        store = InMemoryGraphStore()
        e = CanonicalEntity(type=NodeType.PERSON, canonical_name=LangString.of(de="solo"))
        store.nodes[e.id] = e
        assert compute_interlock_matrix(store) == {"nodes": [], "cells": []}


class TestTenure:
    def _chamber(self) -> InMemoryGraphStore:
        s = InMemoryGraphStore()
        council = CanonicalEntity(
            type=NodeType.COUNCIL, canonical_name=LangString.of(de="Nationalrat")
        )
        s.nodes[council.id] = council

        def seated(name: str, frm: date, to: date | None) -> None:
            p = CanonicalEntity(type=NodeType.PERSON, canonical_name=LangString.of(de=name))
            s.nodes[p.id] = p
            e = CanonicalEdge(
                predicate=Predicate.MEMBER_OF,
                subject_id=p.id,
                object_id=council.id,
                confidence=0.9,
                observation_ids=(uuid4(),),
                temporal=Bitemporal(validity=ValidityPeriod(valid_from=frm, valid_to=to)),
            )
            s.edges[e.id] = e

        seated("Senior", date(2007, 12, 3), None)  # ongoing → sitting, most tenure
        seated("Freshman", date(2023, 12, 4), None)  # ongoing → sitting
        seated("Departed", date(2011, 12, 5), date(2019, 12, 1))  # left → excluded
        return s

    def test_only_sitting_members_with_entry(self) -> None:
        res = compute_tenure(self._chamber(), as_of=date(2026, 1, 1))
        names = [m["name"] for m in res["members"]]
        assert names == ["Senior", "Freshman"]  # departed excluded, sorted by entry year
        assert res["n_members"] == 2
        assert res["members"][0]["tenure_years"] == 2026 - 2007

    def test_cohorts_group_by_entry_year(self) -> None:
        res = compute_tenure(self._chamber(), as_of=date(2026, 1, 1))
        years = {c["year"]: c["total"] for c in res["cohorts"]}
        assert years == {2007: 1, 2023: 1}
