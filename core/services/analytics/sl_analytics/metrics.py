"""Descriptive structural analytics over the canonical graph.

CRITICAL (ADR 0002): everything here is a **structural descriptor**, never a judgment. These
metrics describe connectivity and overlap; they say nothing about corruption, intent, bias, or
wrongdoing. Outputs are tagged ``DERIVED`` and must never be written back into the fact tier or
presented with evaluative framing.

Implemented in pure Python over the in-memory graph so they are portable and testable. At scale
the same metrics (degree/betweenness/eigenvector centrality, community detection) are computed
server-side with Neo4j GDS; see the ``gds`` extra.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

from sl_schema import (
    MANDATE_PREDICATES,
    ORG_TYPES,
    CanonicalEdge,
    CanonicalEntity,
    NodeType,
    Predicate,
)

MODE = "DERIVED"  # provenance kind for every output here

# Re-exported from the schema so the whole analytics layer shares one definition (these were
# previously copied per-module and drifted). Aliased with the historical private names.
_ORG_TYPES = ORG_TYPES
_MANDATE_PREDICATES = MANDATE_PREDICATES


class ReadableGraph(Protocol):
    nodes: dict[UUID, CanonicalEntity]
    edges: dict[UUID, CanonicalEdge]


def _pair(a: UUID, b: UUID) -> tuple[UUID, UUID]:
    return (a, b) if str(a) <= str(b) else (b, a)


@dataclass(frozen=True)
class Interlock:
    """Two entities linked through one or more shared intermediaries (descriptive only)."""

    a: UUID
    b: UUID
    shared: tuple[UUID, ...]

    @property
    def strength(self) -> int:
        return len(self.shared)


@dataclass
class AnalyticsReport:
    mode: str = MODE
    degree_centrality: dict[UUID, int] = field(default_factory=dict)
    org_interlocks: list[Interlock] = field(default_factory=list)
    person_co_mandates: list[Interlock] = field(default_factory=list)
    committee_co_membership: list[Interlock] = field(default_factory=list)
    mandate_concentration: dict[UUID, int] = field(default_factory=dict)


def degree_centrality(graph: ReadableGraph) -> dict[UUID, int]:
    """Number of incident edges per node. The simplest structural prominence descriptor."""
    deg: dict[UUID, int] = dict.fromkeys(graph.nodes, 0)
    for e in graph.edges.values():
        deg[e.subject_id] = deg.get(e.subject_id, 0) + 1
        deg[e.object_id] = deg.get(e.object_id, 0) + 1
    return deg


def _person_org_mandates(
    graph: ReadableGraph,
) -> tuple[dict[UUID, set[UUID]], dict[UUID, set[UUID]]]:
    person_orgs: dict[UUID, set[UUID]] = defaultdict(set)
    org_persons: dict[UUID, set[UUID]] = defaultdict(set)
    for e in graph.edges.values():
        if e.predicate not in _MANDATE_PREDICATES:
            continue
        subj, obj = graph.nodes.get(e.subject_id), graph.nodes.get(e.object_id)
        if subj is None or obj is None:
            continue
        if subj.type is NodeType.PERSON and obj.type in _ORG_TYPES:
            person_orgs[e.subject_id].add(e.object_id)
            org_persons[e.object_id].add(e.subject_id)
    return person_orgs, org_persons


def _interlocks_from(membership: dict[UUID, set[UUID]]) -> list[Interlock]:
    """Given member→groups, return pairs of *members* that share ≥1 group."""
    shared: dict[tuple[UUID, UUID], set[UUID]] = defaultdict(set)
    groups_to_members: dict[UUID, set[UUID]] = defaultdict(set)
    for member, groups in membership.items():
        for g in groups:
            groups_to_members[g].add(member)
    for g, members in groups_to_members.items():
        members_list = sorted(members, key=str)
        for i in range(len(members_list)):
            for j in range(i + 1, len(members_list)):
                shared[_pair(members_list[i], members_list[j])].add(g)
    return [
        Interlock(a=a, b=b, shared=tuple(sorted(g, key=str)))
        for (a, b), g in sorted(shared.items(), key=lambda kv: str(kv[0]))
    ]


def interlocking_directorates(graph: ReadableGraph) -> tuple[list[Interlock], list[Interlock]]:
    """(org_interlocks, person_co_mandates).

    org_interlocks: organisation pairs sharing ≥1 person (shared directors/mandate holders).
    person_co_mandates: person pairs sharing ≥1 organisation.
    """
    person_orgs, org_persons = _person_org_mandates(graph)
    # Grouping persons by their shared orgs yields person↔person co-mandate pairs;
    # grouping orgs by their shared persons yields org↔org interlock pairs.
    person_co_mandates = _interlocks_from(person_orgs)
    org_interlocks = _interlocks_from(org_persons)
    return org_interlocks, person_co_mandates


def committee_co_membership(graph: ReadableGraph) -> list[Interlock]:
    """Person pairs sitting on ≥1 common committee."""
    person_committees: dict[UUID, set[UUID]] = defaultdict(set)
    for e in graph.edges.values():
        if e.predicate is not Predicate.SITS_ON_COMMITTEE:
            continue
        subj, obj = graph.nodes.get(e.subject_id), graph.nodes.get(e.object_id)
        if subj and obj and subj.type is NodeType.PERSON and obj.type is NodeType.COMMITTEE:
            person_committees[e.subject_id].add(e.object_id)
    return _interlocks_from(person_committees)


def mandate_concentration(graph: ReadableGraph) -> dict[UUID, int]:
    """Per person, the count of distinct organisation mandates held."""
    person_orgs, _ = _person_org_mandates(graph)
    return {p: len(orgs) for p, orgs in person_orgs.items()}


def compute_all(graph: ReadableGraph) -> AnalyticsReport:
    org_interlocks, person_co_mandates = interlocking_directorates(graph)
    return AnalyticsReport(
        degree_centrality=degree_centrality(graph),
        org_interlocks=org_interlocks,
        person_co_mandates=person_co_mandates,
        committee_co_membership=committee_co_membership(graph),
        mandate_concentration=mandate_concentration(graph),
    )
