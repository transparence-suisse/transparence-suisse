"""Shortest-path connection finder over the canonical graph.

Given two entity ids, return the shortest *substantive* chain of ties linking them. BFS over an
undirected projection — adjacency built fresh per call. Predicate + direction are recorded with
each edge so the UI can read paths naturally ("Alice sits on the board of Foo AG ─ which also has
Bob on its board ─").

Universal hubs (party / council / parliamentary group) are skipped by default: every MP is in a
party and a council, so leaving them in the projection collapses every pair into a 2-hop "via the
chamber" walk, which carries no real signal. The caller can opt back in via ``via='all'``.

The result is descriptive structure only (ADR 0002). The fact that two people are reachable
through a common board seat is a record of co-presence on that body — never an implication of
coordination, intent or wrongdoing.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

from sl_schema import TRIVIAL_HUBS, Predicate

from sl_analytics.metrics import ReadableGraph

ViaPolicy = Literal["substantive", "all"]


@dataclass(frozen=True)
class Hop:
    """One step on a path: the next node, plus the edge that gets you there."""

    node_id: UUID
    edge_id: UUID
    predicate: Predicate
    # The hop's edge as a directed fact: was it ``from_node → node`` (out) or the reverse (in)?
    # Lets the UI render the predicate naturally regardless of BFS direction.
    direction: Literal["out", "in"]


@dataclass
class PathResult:
    found: bool
    a: UUID
    b: UUID
    # ``nodes[0]`` is always ``a``; the rest are hops to ``b``. Empty when ``a == b`` and identical.
    nodes: list[UUID] = field(default_factory=list)
    hops: list[Hop] = field(default_factory=list)
    via: ViaPolicy = "substantive"


def _build_adjacency(
    graph: ReadableGraph, *, via: ViaPolicy, exclude: frozenset[UUID] = frozenset()
) -> dict[UUID, list[tuple[UUID, UUID, Predicate, str]]]:
    """Undirected adjacency: node → list of (neighbour, edge_id, predicate, direction).

    Each undirected edge is recorded twice (once at each endpoint) with the predicate's natural
    direction noted so the caller can reconstruct human-readable phrases.

    When ``via='substantive'``, edges touching a universal-hub node type (party / council /
    parliamentary group) are dropped — they connect almost everyone and would otherwise dominate
    short paths with structurally vacuous routes.

    ``exclude`` is the set of node ids the BFS must never traverse. Used by the UI when a reader
    pins an intermediate node as "uninteresting" and asks for the next-best alternative path.
    """
    skip = frozenset() if via == "all" else TRIVIAL_HUBS
    adj: dict[UUID, list[tuple[UUID, UUID, Predicate, str]]] = defaultdict(list)
    for e in graph.edges.values():
        if e.subject_id == e.object_id:
            continue
        if e.subject_id in exclude or e.object_id in exclude:
            continue
        subj = graph.nodes.get(e.subject_id)
        obj = graph.nodes.get(e.object_id)
        if subj is None or obj is None:
            continue
        if subj.type in skip or obj.type in skip:
            continue
        adj[e.subject_id].append((e.object_id, e.id, e.predicate, "out"))
        adj[e.object_id].append((e.subject_id, e.id, e.predicate, "in"))
    return adj


def shortest_path(
    graph: ReadableGraph,
    a: UUID,
    b: UUID,
    *,
    via: ViaPolicy = "substantive",
    max_depth: int = 8,
    exclude: frozenset[UUID] | None = None,
) -> PathResult:
    """BFS from ``a`` to ``b`` over the (optionally substantive) undirected projection.

    Returns a ``PathResult`` with ``found=False`` if the two nodes are not connected within
    ``max_depth`` hops; otherwise the chain of nodes + hops needed to walk from ``a`` to ``b``.

    ``exclude`` is an opt-in set of node ids the BFS must avoid — used by the path UI to surface
    alternative routes after a reader pins an intermediate node as "uninteresting". The endpoints
    themselves are never excluded (an excluded endpoint simply yields ``found=False``).
    """
    if a == b:
        return PathResult(found=True, a=a, b=b, nodes=[a], hops=[], via=via)
    if a not in graph.nodes or b not in graph.nodes:
        return PathResult(found=False, a=a, b=b, via=via)
    skip = exclude or frozenset()
    if a in skip or b in skip:
        return PathResult(found=False, a=a, b=b, via=via)

    adj = _build_adjacency(graph, via=via, exclude=skip)

    # parent[node] = (predecessor, edge_id, predicate, direction taken from predecessor → node)
    parent: dict[UUID, tuple[UUID, UUID, Predicate, str]] = {}
    depth: dict[UUID, int] = {a: 0}
    q: deque[UUID] = deque([a])
    while q:
        v = q.popleft()
        if depth[v] >= max_depth:
            continue
        for nbr, eid, pred, direction in adj.get(v, ()):
            if nbr in depth:
                continue
            depth[nbr] = depth[v] + 1
            parent[nbr] = (v, eid, pred, direction)
            if nbr == b:
                # Reconstruct by walking parents from b back to a.
                rev_nodes: list[UUID] = [b]
                rev_hops: list[Hop] = []
                cur = b
                while cur != a:
                    pred_node, eid, pred_p, dir_p = parent[cur]
                    rev_hops.append(
                        Hop(node_id=cur, edge_id=eid, predicate=pred_p, direction=dir_p)
                    )
                    cur = pred_node
                    rev_nodes.append(cur)
                rev_nodes.reverse()
                rev_hops.reverse()
                return PathResult(
                    found=True, a=a, b=b, nodes=rev_nodes, hops=rev_hops, via=via
                )
            q.append(nbr)

    return PathResult(found=False, a=a, b=b, via=via)
