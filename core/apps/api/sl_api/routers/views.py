"""Per-name editorial views: sectors / sector(name) / party(name) / canton(name) / voting /
insights / analytics. All return shaped dicts derived from ``GraphState``."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from sl_api._helpers import node_name
from sl_api.graph_state import get_state
from sl_api.loaders import load_voting
from sl_api.summaries import (
    canton_summary,
    party_summary,
    sector_summary,
    sectors_index,
)

router = APIRouter()


@router.get("/api/insights")
def insights() -> dict[str, Any]:
    """Pre-aggregated bundle for the dashboard + heatmap + interlock views (cached)."""
    return get_state().insights


@router.get("/api/voting")
def voting() -> dict[str, Any]:
    """Roll-call voting over a recent window: cohesion per party and agreement per party pair.

    Served from the ``data/voting.json`` side-car (mtime-cached); produced by
    ``scripts/fetch_votes.py``. Aggregates only: no pair of named members is published."""
    return dict(load_voting())


# Per-name / per-pair derived views — pure functions of (canonical graph, side-cars). The side-car
# loaders mtime-invalidate themselves, so these endpoints don't need their own caches.
@router.get("/api/sector/{name}")
def sector(name: str) -> dict[str, Any]:
    """Orgs in a sector and the number of members holding a mandate there."""
    return sector_summary(get_state().store, name)


@router.get("/api/sectors")
def sectors() -> dict[str, Any]:
    """Index of every classified sector with org and member counts."""
    return sectors_index(get_state().store)


@router.get("/api/party/{name}")
def party(name: str) -> dict[str, Any]:
    """At-a-glance party view: members, demographics, mandate sectors, voting cohesion."""
    res = party_summary(get_state().store, name)
    if res is None:
        raise HTTPException(status_code=404, detail="party not found")
    return res


@router.get("/api/canton/{name}")
def canton(name: str) -> dict[str, Any]:
    """At-a-glance canton view: its delegation, party makeup, mandate sectors."""
    res = canton_summary(get_state().store, name)
    if res is None:
        raise HTTPException(status_code=404, detail="canton not found")
    return res


@router.get("/api/analytics")
def analytics() -> dict[str, Any]:
    state = get_state()
    a = state.analytics

    def interlocks(items: list[Any]) -> list[dict[str, Any]]:
        return [
            {
                "a": str(il.a),
                "a_name": node_name(state, il.a),
                "b": str(il.b),
                "b_name": node_name(state, il.b),
                "shared": [node_name(state, s) for s in il.shared],
            }
            for il in items
        ]

    return {
        "mode": a.mode,
        "disclaimer": "Structural descriptors only; not indicators of wrongdoing or intent.",
        "person_co_mandates": interlocks(a.person_co_mandates),
        "committee_co_membership": interlocks(a.committee_co_membership),
        "org_interlocks": interlocks(a.org_interlocks),
    }
