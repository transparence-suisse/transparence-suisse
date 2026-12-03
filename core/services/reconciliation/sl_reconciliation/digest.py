"""Reproducibility helpers: a deterministic content digest of the canonical graph, plus an
as-of temporal view.

``graph_digest`` hashes the graph's structurally-significant content in a stable order, so two
rebuilds from the same ledger can be proven byte-identical (ADR 0001). ``active_edges_as_of``
uses the bitemporal validity to reconstruct what the graph asserted on a past date.
"""

from __future__ import annotations

import hashlib
from datetime import date
from uuid import UUID

from sl_schema import CanonicalEdge, CanonicalEntity


def _node_line(n: CanonicalEntity) -> str:
    labels = "+".join(sorted(lbl.value for lbl in n.labels))
    return f"N|{n.id}|{labels}|{n.anchor_scheme}={n.anchor_id}|{round(n.confidence, 4)}"


def _edge_line(e: CanonicalEdge) -> str:
    v = e.temporal.validity
    return (
        f"E|{e.id}|{e.predicate.value}|{e.subject_id}->{e.object_id}|"
        f"{round(e.confidence, 4)}|{v.valid_from or ''}..{v.valid_to or ''}|{e.mode.value}"
    )


def graph_digest(nodes: dict[UUID, CanonicalEntity], edges: dict[UUID, CanonicalEdge]) -> str:
    """Stable SHA-256 over the graph's significant content. Identical inputs → identical digest."""
    lines = [_node_line(n) for n in sorted(nodes.values(), key=lambda x: str(x.id))]
    lines += [_edge_line(e) for e in sorted(edges.values(), key=lambda x: str(x.id))]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def active_edges_as_of(edges: dict[UUID, CanonicalEdge], on: date) -> list[CanonicalEdge]:
    """Edges whose real-world validity period includes ``on`` — a reproducible historical view."""
    return [e for e in edges.values() if e.temporal.validity.is_current(on=on)]
