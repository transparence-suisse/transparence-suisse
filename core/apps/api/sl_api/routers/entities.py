"""Entity-centric reads: summary, directory, profile, graph view, ego, compare."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sl_reconciliation import graph_digest
from sl_schema import Lang

from sl_api._helpers import edge_dict, entities_by_str_id
from sl_api.graph_state import get_state
from sl_api.loaders import source_manifest
from sl_api.narrative import relationship_note, type_blurb
from sl_api.network_metrics import compute_ego
from sl_api.summaries import (
    compare_members,
    directory_rows,
    entity_facts,
    photo_for,
    references_for,
)

router = APIRouter()


@router.get("/api/summary")
def summary() -> dict[str, Any]:
    state = get_state()
    by_type: dict[str, int] = {}
    for n in state.store.nodes.values():
        by_type[n.type.value] = by_type.get(n.type.value, 0) + 1
    coverage = state.insights.get("coverage", {}) if isinstance(state.insights, dict) else {}
    sources = source_manifest()
    return {
        "data_source": state.source,
        # Reproducibility receipt (ADR 0001): the same ledger + code version always yields this
        # digest, so any rebuild can be proven byte-identical to what the UI is showing.
        "graph_digest": graph_digest(state.store.nodes, state.store.edges),
        "snapshot_modified": sources["snapshot"]["modified"],
        "sources": sources,
        "tier2": {
            "nodes": state.store.count_nodes(),
            "edges": state.store.count_edges(),
            "nodes_by_type": by_type,
            "pending_review": state.report.review_items,
            "reconciliation_version": state.report.version,
        },
        "coverage": coverage,
    }


@router.get("/api/entities")
def list_entities() -> list[dict[str, Any]]:
    """Every entity, enriched for the browsable directory: party/canton (persons), connection
    count, and a type-appropriate size (mandates held / members reached) for sorting & filtering."""
    return directory_rows(get_state().store)


@router.get("/api/entities/{entity_id}")
def entity_profile(entity_id: str) -> dict[str, Any]:
    state = get_state()
    entity = entities_by_str_id(state).get(entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail="entity not found")
    ties = []
    for e in state.store.edges_for(entity.id):
        tie = edge_dict(state, e, entity.id)
        tie["note"] = relationship_note(tie["predicate"])
        ties.append(tie)
    return {
        "id": str(entity.id),
        "type": entity.type.value,
        "labels": sorted(lbl.value for lbl in entity.labels),
        "name": entity.canonical_name.preferred(Lang.DE),
        "aliases": list(entity.aliases),
        "anchor": f"{entity.anchor_scheme}={entity.anchor_id}" if entity.anchor_scheme else None,
        "confidence": entity.confidence,
        "blurb": type_blurb(entity.type.value),
        "photo": photo_for(entity),
        "facts": entity_facts(state.store, entity),
        "references": references_for(entity),
        "observation_ids": [str(o) for o in entity.observation_ids],
        "ties": ties,
    }


@router.get("/api/graph")
def graph(focus: str | None = None, depth: int = 1, limit: int = 80) -> dict[str, Any]:
    """Nodes+edges for visualisation. With ``focus`` returns a bounded ego-graph (BFS to ``depth``);
    otherwise a top-degree overview capped at ``limit`` nodes (the full graph is large)."""
    state = get_state()
    store = state.store

    if focus:
        try:
            center = UUID(focus)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="bad focus id") from exc
        if center not in store.nodes:
            raise HTTPException(status_code=404, detail="focus not found")
        frontier = {center}
        seen = {center}
        for _ in range(max(0, depth)):
            nxt: set[UUID] = set()
            for nid in frontier:
                for nb in store.neighbors(nid):
                    if nb not in seen:
                        seen.add(nb)
                        nxt.add(nb)
            frontier = nxt
        node_ids = seen
    else:
        deg: dict[UUID, int] = {}
        for e in store.edges.values():
            deg[e.subject_id] = deg.get(e.subject_id, 0) + 1
            deg[e.object_id] = deg.get(e.object_id, 0) + 1
        ranked = sorted(deg.items(), key=lambda kv: kv[1], reverse=True)[:limit]
        node_ids = {nid for nid, _ in ranked}

    nodes = [
        {
            "id": str(nid),
            "label": store.nodes[nid].canonical_name.preferred(Lang.DE),
            "type": store.nodes[nid].type.value,
            "labels": sorted(lbl.value for lbl in store.nodes[nid].labels),
        }
        for nid in node_ids
        if nid in store.nodes
    ]
    edges = [
        {
            "id": str(e.id),
            "source": str(e.subject_id),
            "target": str(e.object_id),
            "predicate": e.predicate.value,
            "confidence": e.confidence,
        }
        for e in store.edges.values()
        if e.subject_id in node_ids and e.object_id in node_ids
    ]
    return {"focus": focus, "nodes": nodes, "edges": edges}


@router.get("/api/ego/{entity_id}")
def ego(entity_id: str) -> dict[str, Any]:
    """Bipartite neighbourhood: focal → its organisations → other MPs reachable through them."""
    state = get_state()
    try:
        if UUID(entity_id) not in state.store.nodes:
            raise HTTPException(status_code=404, detail="entity not found")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="bad id") from exc
    return compute_ego(state.store, entity_id)


@router.get("/api/compare")
def compare(a: str, b: str) -> dict[str, Any]:
    """Two MPs side-by-side: shared mandates, committees, mandate sectors, topics."""
    res = compare_members(get_state().store, a, b)
    if res is None:
        raise HTTPException(status_code=400, detail="both 'a' and 'b' must be PERSON ids")
    return res


