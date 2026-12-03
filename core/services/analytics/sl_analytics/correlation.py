"""Voting similarity ↔ shared affiliation — the headline statistical claim, done carefully.

For every pair of parliamentarians voting on enough common votes, we measure how often they agree
and whether they share a party, a committee, or an organisation. We then correlate agreement with
each (point-biserial r + permutation p), and — crucially — **control for party**, because party
explains most co-voting. The party-stratified organisation correlation answers the real question:
"do shared *organisational* ties relate to voting *beyond* party loyalty?"

Descriptive only: a correlation is not a cause, and the tool says so.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from sl_schema import NodeType, Predicate

from sl_analytics.metrics import ReadableGraph, _person_org_mandates
from sl_analytics.stats import correlation_permutation
from sl_analytics.voting import _vote_vectors


def _membership(
    graph: ReadableGraph, predicate: Predicate, obj_type: NodeType
) -> dict[UUID, set[UUID]]:
    out: dict[UUID, set[UUID]] = {}
    for e in graph.edges.values():
        if e.predicate is predicate:
            obj = graph.nodes.get(e.object_id)
            if obj and obj.type is obj_type:
                out.setdefault(e.subject_id, set()).add(e.object_id)
    return out


@dataclass
class VotingAffiliationResult:
    mode: str = "DERIVED"
    n_pairs: int = 0
    correlations: dict[str, dict[str, float]] = field(default_factory=dict)
    party_controlled_org: dict[str, dict[str, float]] = field(default_factory=dict)
    note: str = "Correlation, not causation. Party is controlled for via stratification."


def voting_affiliation_correlation(
    graph: ReadableGraph, *, min_shared: int = 5, iterations: int = 1000, seed: int = 0
) -> VotingAffiliationResult:
    vectors = _vote_vectors(graph)
    people = sorted(vectors, key=str)
    party = _membership(graph, Predicate.MEMBER_OF, NodeType.PARTY)
    committee = _membership(graph, Predicate.SITS_ON_COMMITTEE, NodeType.COMMITTEE)
    person_orgs, _ = _person_org_mandates(graph)

    agree: list[float] = []
    shared_party: list[float] = []
    shared_committee: list[float] = []
    shared_org: list[float] = []

    for i in range(len(people)):
        for j in range(i + 1, len(people)):
            a, b = people[i], people[j]
            common = vectors[a].keys() & vectors[b].keys()
            if len(common) < min_shared:
                continue
            agree.append(sum(1 for v in common if vectors[a][v] == vectors[b][v]) / len(common))
            shared_party.append(1.0 if party.get(a, set()) & party.get(b, set()) else 0.0)
            shared_committee.append(
                1.0 if committee.get(a, set()) & committee.get(b, set()) else 0.0
            )
            shared_org.append(
                1.0 if person_orgs.get(a, set()) & person_orgs.get(b, set()) else 0.0
            )

    result = VotingAffiliationResult(n_pairs=len(agree))
    if len(agree) < 3:
        return result

    for label, feat in (
        ("shared_party", shared_party),
        ("shared_committee", shared_committee),
        ("shared_org", shared_org),
    ):
        r, p = correlation_permutation(feat, agree, iterations=iterations, seed=seed)
        result.correlations[label] = {"r": round(r, 4), "p": round(p, 4), "n": len(agree)}

    # Party-controlled: org↔agreement within same-party and within different-party pairs.
    for stratum, want in (("same_party", 1.0), ("different_party", 0.0)):
        idx = [k for k, sp in enumerate(shared_party) if sp == want]
        if len(idx) >= 3:
            so = [shared_org[k] for k in idx]
            ag = [agree[k] for k in idx]
            r, p = correlation_permutation(so, ag, iterations=iterations, seed=seed)
            result.party_controlled_org[stratum] = {
                "r": round(r, 4),
                "p": round(p, 4),
                "n": len(idx),
            }
    return result
