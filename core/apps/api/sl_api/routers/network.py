"""Network-shaped analytics: centrality / bridges / interlock-matrix / tenure / demographics /
correlation / shortest-path. The heavy precomputes live as ``@lru_cache``
wrappers registered with the cache registry so a refresh invalidates them automatically."""

from __future__ import annotations

from functools import lru_cache
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sl_analytics import (
    clustering_coefficient,
    communities,
    eigenvector_centrality,
    modularity,
    shortest_path,
    voting_affiliation_correlation,
)
from sl_reconciliation import graph_digest
from sl_schema import Lang, NodeType

from sl_api._helpers import node_name
from sl_api.cache_registry import register
from sl_api.demographics import compute_demographics
from sl_api.diskcache import cached_json
from sl_api.graph_state import REPO, get_state
from sl_api.graphutil import person_party_map
from sl_api.narrative import path_hop_phrase
from sl_api.network_metrics import (
    compute_bridges,
    compute_interlock_matrix,
    compute_tenure,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Cached precomputes — registered so the lifespan warmer and the refresh worker
# both find them via :func:`sl_api.cache_registry.cached_views`.
# ---------------------------------------------------------------------------


@register
@lru_cache(maxsize=1)
def _centrality() -> dict[str, Any]:
    """Centrality + community payload. Betweenness is O(V·E) (~25 s on the live graph); the
    result is cached in-process and on disk keyed by ``graph_digest`` — computed once per distinct
    graph, then served instantly even across restarts. A precomputed sibling artifact under
    ``data/snapshots/centrality_<digest>.json`` is preferred when present (see
    ``scripts/precompute_centrality.py``)."""
    import json

    state = get_state()
    digest = graph_digest(state.store.nodes, state.store.edges)
    snap = REPO / "data" / "snapshots" / f"centrality_{digest[:16]}.json"
    if snap.exists():
        try:
            return json.loads(snap.read_text())
        except (OSError, json.JSONDecodeError):
            pass
    return cached_json("centrality", digest, _compute_centrality)


def _compute_centrality() -> dict[str, Any]:
    state = get_state()
    store = state.store
    ev = eigenvector_centrality(store)
    _local, avg_cc = clustering_coefficient(store)
    comm = communities(store)
    n_comm = len(set(comm.values()))

    def top(scores: dict[UUID, float], *, orgs_only: bool, k: int = 15) -> list[dict[str, Any]]:
        items = []
        for nid, sc in scores.items():
            node = store.get_node(nid)
            if not node or sc <= 0:
                continue
            if orgs_only and node.type is NodeType.PERSON:
                continue
            items.append(
                {"id": str(nid), "name": node.canonical_name.preferred(Lang.DE),
                 "type": node.type.value, "score": round(sc, 5)}
            )
        return sorted(items, key=lambda d: d["score"], reverse=True)[:k]

    return {
        "mode": "DERIVED",
        "disclaimer": "Structural descriptors of organisations only; persons are not ranked.",
        "influence": top(ev, orgs_only=True),
        "avg_clustering": round(avg_cc, 4),
        "communities": n_comm,
        "modularity": round(modularity(store, comm), 4),
    }


@register
@lru_cache(maxsize=1)
def _bridges() -> list[dict[str, Any]]:
    return compute_bridges(get_state().store)


@register
@lru_cache(maxsize=1)
def _interlock_matrix() -> dict[str, Any]:
    return compute_interlock_matrix(get_state().store)


@register
@lru_cache(maxsize=1)
def _tenure() -> dict[str, Any]:
    return compute_tenure(get_state().store)


@register
@lru_cache(maxsize=1)
def _demographics() -> dict[str, Any]:
    return compute_demographics(get_state().store)


# ---------------------------------------------------------------------------
# Route bindings
# ---------------------------------------------------------------------------


@router.get("/api/centrality")
def centrality() -> dict[str, Any]:
    """Bridges (betweenness), influence (eigenvector), clustering + community structure."""
    return _centrality()


@router.get("/api/bridges")
def bridges() -> dict[str, Any]:
    """Organisations ranked by how many parliamentarians they connect + cross-party lift."""
    return {
        "mode": "DERIVED",
        "disclaimer": "Cross-party reach is structural, not an implication of coordination.",
        "bridges": _bridges(),
    }


@router.get("/api/interlock-matrix")
def interlock_matrix() -> dict[str, Any]:
    """MP×MP shared-organisation matrix, ordered by community (reveals block structure)."""
    return _interlock_matrix()


@router.get("/api/tenure")
def tenure() -> dict[str, Any]:
    """Seniority of the sitting chamber from dated council-membership records."""
    return _tenure()


@router.get("/api/demographics")
def demographics() -> dict[str, Any]:
    """Descriptive composition of the sitting chamber: age, gender, party, canton, profession."""
    return _demographics()


@router.get("/api/correlation")
def correlation() -> dict[str, Any]:
    """Voting similarity ↔ shared affiliation, party-controlled (needs ingested votes)."""
    res = voting_affiliation_correlation(get_state().store)
    return {
        "mode": res.mode,
        "note": res.note,
        "n_pairs": res.n_pairs,
        "correlations": res.correlations,
        "party_controlled_org": res.party_controlled_org,
    }


@router.get("/api/path")
def path(
    a: str,
    b: str,
    via: str = "substantive",
    max_depth: int = 8,
    exclude: str = "",
) -> dict[str, Any]:
    """Shortest chain of substantive ties connecting two entities (BFS over the graph).

    ``via='substantive'`` (default) skips universal-hub memberships — party, council, parliamentary
    group — so the path reads as an editorial breadcrumb. ``via='all'`` re-includes those routes.

    ``exclude`` is a comma-separated list of entity ids the BFS must avoid. Use it to ask
    "now show me an alternative path *without* that intermediate node".
    """
    try:
        a_id = UUID(a)
        b_id = UUID(b)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="bad entity id") from exc
    if via not in ("substantive", "all"):
        raise HTTPException(status_code=400, detail="via must be 'substantive' or 'all'")

    excluded_ids: set[UUID] = set()
    if exclude:
        for piece in exclude.split(","):
            piece = piece.strip()
            if not piece:
                continue
            try:
                excluded_ids.add(UUID(piece))
            except ValueError as exc:
                raise HTTPException(
                    status_code=400, detail=f"bad excluded id: {piece}"
                ) from exc

    state = get_state()
    if a_id not in state.store.nodes or b_id not in state.store.nodes:
        raise HTTPException(status_code=404, detail="entity not found")

    res = shortest_path(
        state.store,
        a_id,
        b_id,
        via=via,
        max_depth=max(1, min(12, max_depth)),
        exclude=frozenset(excluded_ids) if excluded_ids else None,
    )
    excluded_payload = [
        {"id": str(eid), "name": node_name(state, eid)}
        for eid in excluded_ids
        if eid in state.store.nodes
    ]
    if not res.found:
        return {
            "found": False,
            "via": res.via,
            "a": {"id": a, "name": node_name(state, a_id)},
            "b": {"id": b, "name": node_name(state, b_id)},
            "excluded": excluded_payload,
            "note": (
                "No substantive path under "
                f"depth {max_depth} via '{via}'"
                + (" with the current exclusions" if excluded_ids else "")
                + ". Try via='all' to include party/council hubs, or remove an exclusion."
            ),
        }

    party = person_party_map(state.store)

    def _node_payload(nid: UUID) -> dict[str, Any]:
        node = state.store.get_node(nid)
        return {
            "id": str(nid),
            "name": node_name(state, nid),
            "type": node.type.value if node else "?",
            "party": party.get(nid, ""),
        }

    nodes = [_node_payload(nid) for nid in res.nodes]
    hops = [
        {
            "node_id": str(h.node_id),
            "edge_id": str(h.edge_id),
            "predicate": h.predicate.value,
            "direction": h.direction,
            "phrase": path_hop_phrase(h.predicate.value, h.direction),
        }
        for h in res.hops
    ]
    return {
        "found": True,
        "via": res.via,
        "length": len(res.hops),
        "nodes": nodes,
        "hops": hops,
        "excluded": excluded_payload,
        "disclaimer": (
            "Structural co-presence only — never an implication of coordination or intent."
        ),
    }
