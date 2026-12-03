from datetime import date
from uuid import UUID, uuid4

from sl_analytics import network_trajectory, voting_affiliation_correlation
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

    def edge(
        self, pred: Predicate, a: UUID, b: UUID, *, validity: ValidityPeriod | None = None
    ) -> None:
        e = CanonicalEdge(
            predicate=pred, subject_id=a, object_id=b, confidence=0.95, observation_ids=(uuid4(),),
            temporal=Bitemporal(validity=validity or ValidityPeriod()),
        )
        self.edges[e.id] = e


def test_voting_affiliation_party_drives_agreement() -> None:
    s = _Store()
    people = [s.node(NodeType.PERSON, f"p{i}") for i in range(4)]
    partyA = s.node(NodeType.PARTY, "A")
    partyB = s.node(NodeType.PARTY, "B")
    for p in people[:2]:
        s.edge(Predicate.MEMBER_OF, p, partyA)
    for p in people[2:]:
        s.edge(Predicate.MEMBER_OF, p, partyB)
    votes = [s.node(NodeType.PARLIAMENTARY_VOTE, f"v{i}") for i in range(6)]
    # Party A votes FOR everything; party B votes AGAINST everything.
    for p in people[:2]:
        for v in votes:
            s.edge(Predicate.VOTED_FOR, p, v)
    for p in people[2:]:
        for v in votes:
            s.edge(Predicate.VOTED_AGAINST, p, v)

    res = voting_affiliation_correlation(s, min_shared=3, iterations=500, seed=1)  # type: ignore[arg-type]
    assert res.n_pairs == 6  # all pairs share 6 votes
    sp = res.correlations["shared_party"]
    assert sp["r"] > 0.9  # shared party strongly predicts agreement
    assert sp["p"] < 0.1


def test_voting_affiliation_no_votes() -> None:
    s = _Store()
    s.node(NodeType.PERSON, "x")
    assert voting_affiliation_correlation(s).n_pairs == 0  # type: ignore[arg-type]


def test_voting_affiliation_shared_org_within_same_party() -> None:
    """Party-controlled: within a single party, MPs who share an outside organisation should
    agree more often than those who don't. This is the audit's "beyond party loyalty" check —
    without votes folded into the canonical graph, ``/api/correlation`` would never exercise it."""
    s = _Store()
    party = s.node(NodeType.PARTY, "Party-X")
    org = s.node(NodeType.COMPANY, "Shared AG")
    insiders = [s.node(NodeType.PERSON, f"in{i}") for i in range(3)]
    outsiders = [s.node(NodeType.PERSON, f"out{i}") for i in range(3)]
    for p in insiders + outsiders:
        s.edge(Predicate.MEMBER_OF, p, party)
    for p in insiders:
        s.edge(Predicate.BOARD_MEMBER_OF, p, org)

    votes = [s.node(NodeType.PARLIAMENTARY_VOTE, f"v{i}") for i in range(8)]
    # Insiders all vote FOR every motion → 100 % agreement among them.
    for p in insiders:
        for v in votes:
            s.edge(Predicate.VOTED_FOR, p, v)
    # Outsiders split: half FOR, half AGAINST so within-group agreement is far lower.
    for i, p in enumerate(outsiders):
        for j, v in enumerate(votes):
            s.edge(Predicate.VOTED_FOR if (i + j) % 2 == 0 else Predicate.VOTED_AGAINST, p, v)

    res = voting_affiliation_correlation(s, min_shared=3, iterations=400, seed=0)  # type: ignore[arg-type]
    same = res.party_controlled_org.get("same_party")
    assert same is not None, "expected the party-controlled stratum to populate"
    # Sharing the organisation predicts higher agreement, even within one party.
    assert same["r"] > 0.3, f"expected positive within-party shared_org r, got {same['r']}"
    assert same["n"] >= 9


def test_network_trajectory_grows_over_time() -> None:
    s = _Store()
    a = s.node(NodeType.PERSON, "a")
    b = s.node(NodeType.COMPANY, "b")
    c = s.node(NodeType.COMPANY, "c")
    s.edge(Predicate.BOARD_MEMBER_OF, a, b, validity=ValidityPeriod(valid_from=date(2015, 1, 1)))
    s.edge(Predicate.BOARD_MEMBER_OF, a, c, validity=ValidityPeriod(valid_from=date(2020, 1, 1)))
    traj = network_trajectory(s, [date(2010, 1, 1), date(2018, 1, 1), date(2024, 1, 1)])  # type: ignore[arg-type]
    assert [t.edges for t in traj] == [0, 1, 2]
    assert traj[-1].nodes >= traj[0].nodes
