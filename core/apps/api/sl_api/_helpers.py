"""Cross-router helpers reused by ``apps/api/sl_api/routers/*``.

Anything that two or more route bodies need lives here — the canonical entity name, the tie/edge
serialiser, the observation lookup. Co-locating these avoids the previous "import-route-module
to use its private helper" pattern that subtly coupled routes to each other.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sl_provenance import get_source
from sl_reconciliation import InMemoryGraphStore
from sl_schema import CanonicalEdge, CanonicalEntity, Lang, NodeType, Predicate

from sl_api.graph_state import GraphState


def entities_by_str_id(state: GraphState) -> dict[str, CanonicalEntity]:
    return {str(e.id): e for e in state.store.nodes.values()}


def node_name(arg: GraphState | InMemoryGraphStore, node_id: UUID) -> str:
    """Preferred German display name for a node id, or '?' if unknown.

    Accepts either a ``GraphState`` (the API route-handler context) or a raw ``InMemoryGraphStore``
    (the analytics-helper context). Single helper replaces the previous duplicate in graphutil.
    """
    store = arg.store if isinstance(arg, GraphState) else arg
    n = store.get_node(node_id)
    return (n.canonical_name.preferred(Lang.DE) or "?") if n else "?"


def person_party_map(store: InMemoryGraphStore) -> dict[UUID, str]:
    """Map each person to their party name via the first MEMBER_OF → PARTY edge."""
    out: dict[UUID, str] = {}
    for e in store.edges.values():
        if e.predicate is Predicate.MEMBER_OF:
            obj = store.get_node(e.object_id)
            if obj and obj.type is NodeType.PARTY and e.subject_id not in out:
                out[e.subject_id] = obj.canonical_name.preferred(Lang.DE) or "?"
    return out


def edge_dict(state: GraphState, edge: CanonicalEdge, focus: UUID) -> dict[str, Any]:
    """One tie's payload from a focal entity's perspective. The ``direction`` field lets the UI
    flip phrasing — "X sits on the board of Y" → "Y has on its board X" — without re-issuing the
    query."""
    other_id = edge.object_id if edge.subject_id == focus else edge.subject_id
    other = state.store.get_node(other_id)
    return {
        "edge_id": str(edge.id),
        "predicate": edge.predicate.value,
        "direction": "out" if edge.subject_id == focus else "in",
        "other_id": str(other_id),
        "other_name": node_name(state, other_id),
        "other_type": other.type.value if other else None,
        "confidence": edge.confidence,
        "mode": edge.mode.value,
        "valid_from": edge.temporal.validity.valid_from,
        "valid_to": edge.temporal.validity.valid_to,
        "corroboration": int(edge.attributes.get("corroboration", "1")),
        "sources": edge.attributes.get("sources", ""),
        "evidence_count": len(edge.observation_ids),
        "observation_ids": [str(o) for o in edge.observation_ids],
    }


def observation_payload(state: GraphState, obs_id: str) -> dict[str, Any] | None:
    """Resolve an observation id to its full provenance: source, document, method, raw fact.

    Both relationship and entity observations are queried in O(1) — relationship via the ledger's
    own index, entity via the per-state ``entity_observations_by_id`` index built at GraphState
    construction time.
    """
    try:
        oid = UUID(obs_id)
    except ValueError:
        return None
    obs = state.ledger.get(oid)
    if obs is not None:
        src = get_source(obs.source_id)
        return {
            "id": str(obs.id),
            "kind": "relationship",
            "source_id": obs.source_id,
            "source_name": src.name,
            "source_tier": src.tier.value,
            "predicate": obs.predicate.value,
            "subject": obs.subject.label,
            "object": obs.object.label,
            "extraction_method": obs.extraction_method.value,
            "confidence": obs.confidence,
            "document": {
                "uri": obs.document.uri,
                "sha256": obs.document.content_sha256,
                "record_id": obs.document.source_record_id,
                "retrieved_at": obs.document.retrieved_at.isoformat(),
            },
        }
    eo = state.entity_observations_by_id.get(oid)
    if eo is not None:
        src = get_source(eo.source_id)
        return {
            "id": str(eo.id),
            "kind": "entity",
            "source_id": eo.source_id,
            "source_name": src.name,
            "node": eo.node.label,
            "extraction_method": eo.extraction_method.value,
            "document": {"uri": eo.document.uri, "sha256": eo.document.content_sha256},
        }
    return None
