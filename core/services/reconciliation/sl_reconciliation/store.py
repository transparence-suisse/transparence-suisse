"""Canonical graph store interface + an in-memory implementation.

Upserts are idempotent on canonical id, so reconciliation can run repeatedly and converge to the
same Tier-2 graph. The in-memory store lets the whole reconciliation pipeline be tested without a
running Neo4j.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, runtime_checkable
from uuid import UUID

from sl_schema import CanonicalEdge, CanonicalEntity


@runtime_checkable
class GraphStore(Protocol):
    def apply_constraints(self) -> None: ...
    def upsert_entities(self, entities: Iterable[CanonicalEntity]) -> int: ...
    def upsert_edges(self, edges: Iterable[CanonicalEdge]) -> int: ...
    def count_nodes(self) -> int: ...
    def count_edges(self) -> int: ...


class InMemoryGraphStore:
    """Dict-backed canonical graph. Implements ``GraphStore`` and adds query helpers."""

    def __init__(self) -> None:
        self.nodes: dict[UUID, CanonicalEntity] = {}
        self.edges: dict[UUID, CanonicalEdge] = {}

    def apply_constraints(self) -> None:  # nothing to enforce in memory
        return None

    def upsert_entities(self, entities: Iterable[CanonicalEntity]) -> int:
        n = 0
        for e in entities:
            self.nodes[e.id] = e
            n += 1
        return n

    def upsert_edges(self, edges: Iterable[CanonicalEdge]) -> int:
        n = 0
        for edge in edges:
            self.edges[edge.id] = edge
            n += 1
        return n

    def count_nodes(self) -> int:
        return len(self.nodes)

    def count_edges(self) -> int:
        return len(self.edges)

    # --- query helpers (used by tests and, later, the API) ---
    def get_node(self, node_id: UUID) -> CanonicalEntity | None:
        return self.nodes.get(node_id)

    def edges_for(self, node_id: UUID) -> list[CanonicalEdge]:
        return [
            e for e in self.edges.values() if node_id in (e.subject_id, e.object_id)
        ]

    def neighbors(self, node_id: UUID) -> set[UUID]:
        out: set[UUID] = set()
        for e in self.edges_for(node_id):
            out.add(e.object_id if e.subject_id == node_id else e.subject_id)
        return out
