"""Descriptive voting analytics, aggregated over parties.

For every pair of parties, report the share of votes on which their members agreed, pooled over
all member pairs that voted on enough common votes. The unit is the party pair: no pair of named
persons and no per-member score is produced (rule: persons are neither scored nor ranked).
Purely descriptive co-voting structure; not a judgment of alignment or intent.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sl_schema import NodeType, Predicate

from sl_analytics.metrics import ReadableGraph


@dataclass(frozen=True)
class PartyAgreement:
    party_a: UUID
    party_b: UUID
    member_pairs: int
    shared_votes: int
    agreements: int

    @property
    def agreement_ratio(self) -> float:
        return self.agreements / self.shared_votes if self.shared_votes else 0.0


def _vote_vectors(graph: ReadableGraph) -> dict[UUID, dict[UUID, int]]:
    """person → {vote_id: +1 (for) | -1 (against)}. Internal: feeds aggregate statistics only."""
    vectors: dict[UUID, dict[UUID, int]] = {}
    for e in graph.edges.values():
        if e.predicate not in (Predicate.VOTED_FOR, Predicate.VOTED_AGAINST):
            continue
        subj = graph.nodes.get(e.subject_id)
        if not subj or subj.type is not NodeType.PERSON:
            continue
        value = 1 if e.predicate is Predicate.VOTED_FOR else -1
        vectors.setdefault(e.subject_id, {})[e.object_id] = value
    return vectors


def _party_of(graph: ReadableGraph) -> dict[UUID, UUID]:
    out: dict[UUID, UUID] = {}
    for e in graph.edges.values():
        if e.predicate is Predicate.MEMBER_OF:
            obj = graph.nodes.get(e.object_id)
            if obj and obj.type is NodeType.PARTY:
                out.setdefault(e.subject_id, e.object_id)
    return out


def party_voting_agreement(graph: ReadableGraph, *, min_shared: int = 3) -> list[PartyAgreement]:
    """Pooled co-voting agreement per party pair (members of the same party appear as a pair of
    identical parties). Only member pairs sharing >= ``min_shared`` votes count. Most similar
    party pair first."""
    vectors = _vote_vectors(graph)
    party = _party_of(graph)
    people = sorted((p for p in vectors if p in party), key=str)
    acc: dict[tuple[UUID, UUID], list[int]] = {}
    for i in range(len(people)):
        for j in range(i + 1, len(people)):
            va, vb = vectors[people[i]], vectors[people[j]]
            shared = va.keys() & vb.keys()
            if len(shared) < min_shared:
                continue
            agree = sum(1 for v in shared if va[v] == vb[v])
            key = tuple(sorted((party[people[i]], party[people[j]]), key=str))
            cell = acc.setdefault(key, [0, 0, 0])  # type: ignore[arg-type]
            cell[0] += 1
            cell[1] += len(shared)
            cell[2] += agree
    out = [
        PartyAgreement(party_a=k[0], party_b=k[1], member_pairs=c[0], shared_votes=c[1], agreements=c[2])
        for k, c in acc.items()
    ]
    out.sort(key=lambda s: (s.agreement_ratio, s.shared_votes), reverse=True)
    return out
