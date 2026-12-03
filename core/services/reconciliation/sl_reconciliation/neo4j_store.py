"""Neo4j-backed canonical graph store (Tier 2).

Idempotent: nodes are ``MERGE``d on ``id`` and edges on their deterministic ``id`` property, so
re-running reconciliation converges rather than duplicating. Labels and relationship types come
from the controlled vocabulary (``NodeType`` / ``Predicate``) and are validated before being
formatted into Cypher — they are never free user input, so this is injection-safe.

Requires the ``neo4j`` extra: ``pip install sl-reconciliation[neo4j]``.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from sl_schema import CanonicalEdge, CanonicalEntity, NodeType, Predicate

_VALID_LABELS = {t.value for t in NodeType}
_VALID_RELTYPES = {p.value for p in Predicate}


def _labels(entity: CanonicalEntity) -> str:
    labels = [entity.type.value, *(lbl.value for lbl in entity.extra_labels)]
    for label in labels:
        if label not in _VALID_LABELS:  # defense-in-depth; enum guarantees this
            raise ValueError(f"illegal label {label!r}")
    return ":".join([":Entity", *labels])


def _entity_props(e: CanonicalEntity) -> dict[str, Any]:
    props: dict[str, Any] = {
        "id": str(e.id),
        "type": e.type.value,
        "canonical_name": e.canonical_name.preferred() or "",
        "names": [f"{lang.value}:{val}" for lang, val in e.canonical_name.values.items()],
        "aliases": list(e.aliases),
        "confidence": e.confidence,
        "observation_ids": [str(o) for o in e.observation_ids],
    }
    if e.anchor_scheme and e.anchor_id:
        props["anchor_scheme"] = e.anchor_scheme
        props["anchor_id"] = e.anchor_id
    for k, v in e.attributes.items():
        props[f"attr_{k}"] = v
    return props


def _edge_props(edge: CanonicalEdge) -> dict[str, Any]:
    v = edge.temporal.validity
    props: dict[str, Any] = {
        "id": str(edge.id),
        "confidence": edge.confidence,
        "mode": edge.mode.value,
        "recorded_at": edge.temporal.recorded_at.isoformat(),
        "observation_ids": [str(o) for o in edge.observation_ids],
        "valid_from": v.valid_from.isoformat() if v.valid_from else None,
        "valid_to": v.valid_to.isoformat() if v.valid_to else None,
    }
    if edge.inference_method:
        props["inference_method"] = edge.inference_method
    for k, val in edge.attributes.items():
        props[f"attr_{k}"] = val
    return props


class Neo4jGraphStore:
    def __init__(self, uri: str, user: str, password: str) -> None:
        from neo4j import GraphDatabase

        self._driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self) -> None:
        self._driver.close()

    def apply_constraints(self) -> None:
        with self._driver.session() as session:
            session.run(
                "CREATE CONSTRAINT entity_id IF NOT EXISTS "
                "FOR (n:Entity) REQUIRE n.id IS UNIQUE"
            )

    def upsert_entities(self, entities: Iterable[CanonicalEntity]) -> int:
        # Group by label signature so each batch shares one (static, validated) label clause.
        by_labels: dict[str, list[dict[str, Any]]] = {}
        for e in entities:
            by_labels.setdefault(_labels(e), []).append(_entity_props(e))
        total = 0
        with self._driver.session() as session:
            for label_clause, rows in by_labels.items():
                query = (
                    f"UNWIND $rows AS row "
                    f"MERGE (n:Entity {{id: row.id}}) SET n += row SET n{label_clause}"
                )
                session.run(query, rows=rows)
                total += len(rows)
        return total

    def upsert_edges(self, edges: Iterable[CanonicalEdge]) -> int:
        by_type: dict[str, list[dict[str, Any]]] = {}
        for edge in edges:
            reltype = edge.predicate.value
            if reltype not in _VALID_RELTYPES:
                raise ValueError(f"illegal relationship type {reltype!r}")
            by_type.setdefault(reltype, []).append(
                {
                    "subject_id": str(edge.subject_id),
                    "object_id": str(edge.object_id),
                    "props": _edge_props(edge),
                }
            )
        total = 0
        with self._driver.session() as session:
            for reltype, rows in by_type.items():
                query = (
                    "UNWIND $rows AS row "
                    "MATCH (s:Entity {id: row.subject_id}) "
                    "MATCH (o:Entity {id: row.object_id}) "
                    f"MERGE (s)-[r:{reltype} {{id: row.props.id}}]->(o) "
                    "SET r += row.props"
                )
                session.run(query, rows=rows)
                total += len(rows)
        return total

    def count_nodes(self) -> int:
        with self._driver.session() as session:
            return int(session.run("MATCH (n:Entity) RETURN count(n) AS c").single()["c"])

    def count_edges(self) -> int:
        with self._driver.session() as session:
            return int(session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"])
