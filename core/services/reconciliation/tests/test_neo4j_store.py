"""Neo4j store tests.

Offline: validate the Cypher label clause + property serialisation (no driver needed).
Live: a skip-guarded round-trip that runs only when NEO4J_URI is set (e.g. CI with a service
container). No Docker is available in the default dev sandbox, hence the skip.
"""

import os
from datetime import date
from uuid import uuid4

import pytest
from sl_reconciliation.neo4j_store import _edge_props, _entity_props, _labels
from sl_schema import (
    Bitemporal,
    CanonicalEdge,
    CanonicalEntity,
    LangString,
    NodeType,
    Predicate,
    ValidityPeriod,
)


def _entity() -> CanonicalEntity:
    return CanonicalEntity(
        type=NodeType.PERSON,
        extra_labels=frozenset({NodeType.POLITICIAN}),
        canonical_name=LangString.of(de="Hans Muster", fr="Hans Muster"),
        anchor_scheme="parliament/PersonNumber",
        anchor_id="4001",
        attributes={"canton": "Zürich"},
        observation_ids=(uuid4(),),
    )


class TestCypherGeneration:
    def test_labels_include_entity_and_all_types(self) -> None:
        clause = _labels(_entity())
        assert clause.startswith(":Entity")
        assert ":PERSON" in clause and ":POLITICIAN" in clause

    def test_entity_props_serialised(self) -> None:
        props = _entity_props(_entity())
        assert props["id"] and props["canonical_name"] == "Hans Muster"
        assert props["anchor_id"] == "4001"
        assert props["attr_canton"] == "Zürich"
        assert all(isinstance(o, str) for o in props["observation_ids"])

    def test_edge_props_dates_iso(self) -> None:
        edge = CanonicalEdge(
            predicate=Predicate.BOARD_MEMBER_OF,
            subject_id=uuid4(),
            object_id=uuid4(),
            confidence=0.95,
            observation_ids=(uuid4(),),
            temporal=Bitemporal(validity=ValidityPeriod(valid_from=date(2020, 1, 1))),
        )
        props = _edge_props(edge)
        assert props["valid_from"] == "2020-01-01"
        assert props["confidence"] == 0.95
        assert props["mode"] == "observed"


@pytest.mark.skipif(not os.environ.get("NEO4J_URI"), reason="no live Neo4j configured")
def test_live_roundtrip() -> None:
    from sl_reconciliation.neo4j_store import Neo4jGraphStore

    store = Neo4jGraphStore(
        os.environ["NEO4J_URI"],
        os.environ.get("NEO4J_USER", "neo4j"),
        os.environ["NEO4J_PASSWORD"],
    )
    store.apply_constraints()
    assert store.upsert_entities([_entity()]) == 1
    assert store.count_nodes() >= 1
    store.close()
