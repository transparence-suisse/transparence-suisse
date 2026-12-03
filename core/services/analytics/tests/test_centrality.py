from uuid import UUID, uuid4

from sl_analytics.centrality import (
    betweenness_centrality,
    clustering_coefficient,
    communities,
    eigenvector_centrality,
    modularity,
)
from sl_schema import CanonicalEdge, CanonicalEntity, LangString, NodeType, Predicate


class _Store:
    def __init__(self) -> None:
        self.nodes: dict[UUID, CanonicalEntity] = {}
        self.edges: dict[UUID, CanonicalEdge] = {}

    def add_node(self, name: str) -> UUID:
        e = CanonicalEntity(type=NodeType.PERSON, canonical_name=LangString.of(de=name))
        self.nodes[e.id] = e
        return e.id

    def add_edge(self, a: UUID, b: UUID) -> None:
        e = CanonicalEdge(
            predicate=Predicate.ASSOCIATED_WITH,
            subject_id=a,
            object_id=b,
            confidence=0.9,
            observation_ids=(uuid4(),),
        )
        self.edges[e.id] = e


def _path(n: int) -> tuple[_Store, list[UUID]]:
    s = _Store()
    ids = [s.add_node(f"n{i}") for i in range(n)]
    for i in range(n - 1):
        s.add_edge(ids[i], ids[i + 1])
    return s, ids


def _star(n: int) -> tuple[_Store, list[UUID]]:
    s = _Store()
    ids = [s.add_node(f"n{i}") for i in range(n)]
    for i in range(1, n):
        s.add_edge(ids[0], ids[i])
    return s, ids


class TestBetweenness:
    def test_path_middle_is_highest(self) -> None:
        s, ids = _path(5)
        cb = betweenness_centrality(s, normalized=False)  # type: ignore[arg-type]
        assert cb[ids[2]] > cb[ids[1]] > cb[ids[0]]
        assert cb[ids[0]] == 0.0  # endpoints bridge nothing

    def test_star_center_is_highest(self) -> None:
        s, ids = _star(6)
        cb = betweenness_centrality(s)  # type: ignore[arg-type]
        assert all(cb[ids[0]] >= cb[ids[i]] for i in range(1, 6))


class TestEigenvector:
    def test_star_center_dominates(self) -> None:
        s, ids = _star(6)
        ev = eigenvector_centrality(s)  # type: ignore[arg-type]
        assert all(ev[ids[0]] > ev[ids[i]] for i in range(1, 6))


class TestClustering:
    def test_triangle_is_one(self) -> None:
        s = _Store()
        a, b, c = s.add_node("a"), s.add_node("b"), s.add_node("c")
        s.add_edge(a, b)
        s.add_edge(b, c)
        s.add_edge(a, c)
        local, avg = clustering_coefficient(s)  # type: ignore[arg-type]
        assert local[a] == 1.0 and avg == 1.0

    def test_star_is_zero(self) -> None:
        s, _ids = _star(5)
        _local, avg = clustering_coefficient(s)  # type: ignore[arg-type]
        assert avg == 0.0


class TestCommunities:
    def test_two_cliques_split(self) -> None:
        s = _Store()
        c1 = [s.add_node(f"a{i}") for i in range(4)]
        c2 = [s.add_node(f"b{i}") for i in range(4)]
        for clique in (c1, c2):
            for i in range(len(clique)):
                for j in range(i + 1, len(clique)):
                    s.add_edge(clique[i], clique[j])
        s.add_edge(c1[0], c2[0])  # single bridge
        labels = communities(s)  # type: ignore[arg-type]
        assert labels[c1[1]] == labels[c1[2]]
        assert labels[c2[1]] == labels[c2[2]]
        assert labels[c1[1]] != labels[c2[1]]
        assert modularity(s, labels) > 0.2  # type: ignore[arg-type]
