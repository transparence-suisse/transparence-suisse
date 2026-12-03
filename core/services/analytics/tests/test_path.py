"""Shortest-path BFS over the canonical graph — substantive policy + edge-reconstruction tests."""

from __future__ import annotations

from uuid import UUID, uuid4

from sl_analytics.path import shortest_path
from sl_schema import (
    Bitemporal,
    CanonicalEdge,
    CanonicalEntity,
    LangString,
    NodeType,
    Predicate,
    ValidityPeriod,
)


class _Store:
    def __init__(self) -> None:
        self.nodes: dict[UUID, CanonicalEntity] = {}
        self.edges: dict[UUID, CanonicalEdge] = {}

    def node(self, t: NodeType, name: str) -> UUID:
        e = CanonicalEntity(type=t, canonical_name=LangString.of(de=name))
        self.nodes[e.id] = e
        return e.id

    def edge(self, pred: Predicate, a: UUID, b: UUID) -> None:
        e = CanonicalEdge(
            predicate=pred,
            subject_id=a,
            object_id=b,
            confidence=0.95,
            observation_ids=(uuid4(),),
            temporal=Bitemporal(validity=ValidityPeriod()),
        )
        self.edges[e.id] = e


def test_direct_edge_is_one_hop() -> None:
    s = _Store()
    a = s.node(NodeType.PERSON, "A")
    b = s.node(NodeType.COMPANY, "B")
    s.edge(Predicate.BOARD_MEMBER_OF, a, b)
    r = shortest_path(s, a, b)  # type: ignore[arg-type]
    assert r.found and r.nodes == [a, b]
    assert [h.predicate for h in r.hops] == [Predicate.BOARD_MEMBER_OF]
    assert r.hops[0].direction == "out"


def test_substantive_via_skips_party_council_hub() -> None:
    """Two MPs share a party; that's not a substantive connection."""
    s = _Store()
    a = s.node(NodeType.PERSON, "A")
    b = s.node(NodeType.PERSON, "B")
    party = s.node(NodeType.PARTY, "Party-X")
    s.edge(Predicate.MEMBER_OF, a, party)
    s.edge(Predicate.MEMBER_OF, b, party)
    r = shortest_path(s, a, b)  # type: ignore[arg-type]
    assert not r.found, "default 'substantive' policy must hide party-only paths"

    # via='all' re-includes the party hub and reveals the 2-hop route.
    r_all = shortest_path(s, a, b, via="all")  # type: ignore[arg-type]
    assert r_all.found and r_all.nodes == [a, party, b]


def test_finds_path_via_shared_org() -> None:
    """A → shared company ← B is a 2-hop substantive path."""
    s = _Store()
    a = s.node(NodeType.PERSON, "A")
    b = s.node(NodeType.PERSON, "B")
    org = s.node(NodeType.COMPANY, "Foo AG")
    s.edge(Predicate.BOARD_MEMBER_OF, a, org)
    s.edge(Predicate.BOARD_MEMBER_OF, b, org)
    r = shortest_path(s, a, b)  # type: ignore[arg-type]
    assert r.found and r.nodes == [a, org, b]
    assert r.hops[0].predicate is Predicate.BOARD_MEMBER_OF
    assert r.hops[0].direction == "out"  # a → org
    assert r.hops[1].direction == "in"   # org ← b (i.e. b → org), seen from org's side


def test_unconnected_returns_not_found() -> None:
    s = _Store()
    a = s.node(NodeType.PERSON, "A")
    b = s.node(NodeType.COMPANY, "Lonely AG")
    r = shortest_path(s, a, b)  # type: ignore[arg-type]
    assert not r.found and r.nodes == []


def test_same_node_is_trivial_path() -> None:
    s = _Store()
    a = s.node(NodeType.PERSON, "A")
    r = shortest_path(s, a, a)  # type: ignore[arg-type]
    assert r.found and r.nodes == [a] and r.hops == []


def test_exclude_reroutes_around_pinned_intermediate() -> None:
    """Excluding the shared org forces BFS to find a longer route through a second shared body."""
    s = _Store()
    a = s.node(NodeType.PERSON, "A")
    b = s.node(NodeType.PERSON, "B")
    primary = s.node(NodeType.COMPANY, "Primary AG")  # the natural shortest-path bridge
    alt = s.node(NodeType.FOUNDATION, "Alt Stiftung")  # the alternative route
    s.edge(Predicate.BOARD_MEMBER_OF, a, primary)
    s.edge(Predicate.BOARD_MEMBER_OF, b, primary)
    s.edge(Predicate.BOARD_MEMBER_OF, a, alt)
    s.edge(Predicate.BOARD_MEMBER_OF, b, alt)

    # Without exclusion: pick whichever the BFS finds first (both are 2-hop). Either is fine.
    base = shortest_path(s, a, b)  # type: ignore[arg-type]
    assert base.found and base.nodes[1] in (primary, alt)

    # Excluding the primary bridge must force the route through the alternative.
    rerouted = shortest_path(s, a, b, exclude=frozenset({primary}))  # type: ignore[arg-type]
    assert rerouted.found and rerouted.nodes == [a, alt, b]


def test_exclude_can_disconnect_pair() -> None:
    """When the only connector is excluded, the result must report not-found."""
    s = _Store()
    a = s.node(NodeType.PERSON, "A")
    b = s.node(NodeType.PERSON, "B")
    bridge = s.node(NodeType.COMPANY, "Sole AG")
    s.edge(Predicate.BOARD_MEMBER_OF, a, bridge)
    s.edge(Predicate.BOARD_MEMBER_OF, b, bridge)

    assert shortest_path(s, a, b, exclude=frozenset({bridge})).found is False  # type: ignore[arg-type]


def test_exclude_does_not_disturb_endpoints() -> None:
    """Excluding an endpoint id itself yields not-found without crashing."""
    s = _Store()
    a = s.node(NodeType.PERSON, "A")
    b = s.node(NodeType.COMPANY, "B")
    s.edge(Predicate.BOARD_MEMBER_OF, a, b)
    assert shortest_path(s, a, b, exclude=frozenset({a})).found is False  # type: ignore[arg-type]


def test_max_depth_caps_search() -> None:
    """A chain of length 4 isn't reachable with max_depth=2."""
    s = _Store()
    nodes = [s.node(NodeType.PERSON if i % 2 == 0 else NodeType.COMPANY, f"n{i}") for i in range(5)]
    for i in range(4):
        # Alternate predicate direction so the chain crosses substantive types.
        if i % 2 == 0:
            s.edge(Predicate.BOARD_MEMBER_OF, nodes[i], nodes[i + 1])
        else:
            s.edge(Predicate.BOARD_MEMBER_OF, nodes[i + 1], nodes[i])
    assert shortest_path(s, nodes[0], nodes[4], max_depth=2).found is False  # type: ignore[arg-type]
    assert shortest_path(s, nodes[0], nodes[4], max_depth=4).found is True   # type: ignore[arg-type]
