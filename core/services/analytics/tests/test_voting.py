from uuid import uuid4

from sl_analytics import party_voting_agreement
from sl_schema import CanonicalEdge, CanonicalEntity, LangString, NodeType, Predicate


class _Store:
    def __init__(self) -> None:
        self.nodes: dict = {}
        self.edges: dict = {}


def _person(name: str) -> CanonicalEntity:
    return CanonicalEntity(id=uuid4(), type=NodeType.PERSON, canonical_name=LangString.of(de=name))


def _party(name: str) -> CanonicalEntity:
    return CanonicalEntity(id=uuid4(), type=NodeType.PARTY, canonical_name=LangString.of(de=name))


def _member(p, party) -> CanonicalEdge:
    return CanonicalEdge(
        id=uuid4(), predicate=Predicate.MEMBER_OF, subject_id=p, object_id=party, confidence=0.98,
        observation_ids=(uuid4(),),
    )


def _vote(name: str) -> CanonicalEntity:
    return CanonicalEntity(
        id=uuid4(), type=NodeType.PARLIAMENTARY_VOTE, canonical_name=LangString.of(de=name)
    )


def _ballot(p, v, pred) -> CanonicalEdge:
    return CanonicalEdge(
        id=uuid4(), predicate=pred, subject_id=p, object_id=v, confidence=0.98,
        observation_ids=(uuid4(),),
    )


def test_party_agreement_ratio_is_pooled_over_member_pairs() -> None:
    store = _Store()
    a, b = _person("Max Muster"), _person("Erika Beispiel")
    pa, pb = _party("P1"), _party("P2")
    votes = [_vote(f"v{i}") for i in range(3)]
    for e in (a, b, pa, pb, *votes):
        store.nodes[e.id] = e
    for p, party in ((a.id, pa.id), (b.id, pb.id)):
        m = _member(p, party)
        store.edges[m.id] = m
    # A: for, for, against ; B: for, against, against  → agree on v0 and v2 → 2/3
    plan = [
        (a.id, votes[0].id, Predicate.VOTED_FOR),
        (a.id, votes[1].id, Predicate.VOTED_FOR),
        (a.id, votes[2].id, Predicate.VOTED_AGAINST),
        (b.id, votes[0].id, Predicate.VOTED_FOR),
        (b.id, votes[1].id, Predicate.VOTED_AGAINST),
        (b.id, votes[2].id, Predicate.VOTED_AGAINST),
    ]
    for p, v, pred in plan:
        e = _ballot(p, v, pred)
        store.edges[e.id] = e

    sims = party_voting_agreement(store, min_shared=3)  # type: ignore[arg-type]
    assert len(sims) == 1
    assert {sims[0].party_a, sims[0].party_b} == {pa.id, pb.id}
    assert sims[0].member_pairs == 1
    assert sims[0].shared_votes == 3
    assert sims[0].agreements == 2
    assert abs(sims[0].agreement_ratio - 2 / 3) < 1e-9
    # the result names no person
    assert not hasattr(sims[0], "a") and not hasattr(sims[0], "b")


def test_min_shared_filters() -> None:
    store = _Store()
    a, b = _person("Max Muster"), _person("Erika Beispiel")
    pa = _party("P1")
    v = _vote("only one")
    for e in (a, b, pa, v):
        store.nodes[e.id] = e
    for p in (a.id, b.id):
        m = _member(p, pa.id)
        store.edges[m.id] = m
        e = _ballot(p, v.id, Predicate.VOTED_FOR)
        store.edges[e.id] = e
    assert party_voting_agreement(store, min_shared=3) == []  # type: ignore[arg-type]
