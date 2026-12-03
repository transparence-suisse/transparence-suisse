"""Click-through provenance endpoints: one observation, all observations behind an edge."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException

from sl_api._helpers import observation_payload
from sl_api.graph_state import get_state

router = APIRouter()


@router.get("/api/observations/{observation_id}")
def observation(observation_id: str) -> dict[str, Any]:
    """The exact source record behind a fact. Both relationship + entity observations resolved."""
    payload = observation_payload(get_state(), observation_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="observation not found")
    return payload


@router.get("/api/edges/{edge_id}/evidence")
def edge_evidence(edge_id: str) -> dict[str, Any]:
    """All source observations supporting one canonical edge."""
    state = get_state()
    try:
        eid = UUID(edge_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="bad edge id") from exc
    edge = state.store.edges.get(eid)
    if edge is None:
        raise HTTPException(status_code=404, detail="edge not found")
    evidence = [observation_payload(state, str(o)) for o in edge.observation_ids]
    return {
        "edge_id": str(edge.id),
        "predicate": edge.predicate.value,
        "confidence": edge.confidence,
        "corroboration": int(edge.attributes.get("corroboration", "1")),
        "evidence": [e for e in evidence if e is not None],
    }
