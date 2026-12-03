"""Postgres ledger tests.

Offline: validate the row projection logic (no engine needed).
Live: a skip-guarded round-trip that runs only when LEDGER_DATABASE_URL is set.
"""

import os
from datetime import date

import pytest

pytest.importorskip("sqlalchemy")  # optional extra; not installed in CI

from sl_ledger.postgres import _entity_row, _row
from sl_provenance import (
    DocumentRef,
    EntityObservation,
    ExtractionMethod,
    Observation,
    ObservedNode,
)
from sl_schema import NodeType, Predicate, ValidityPeriod


def _obs() -> Observation:
    return Observation(
        source_id="parliament_odata",
        document=DocumentRef.from_content(
            source_id="parliament_odata", uri="https://x", content=b"x", source_record_id="r1"
        ),
        predicate=Predicate.BOARD_MEMBER_OF,
        subject=ObservedNode(
            type=NodeType.PERSON, label="Hans", source_key="4001",
            source_key_scheme="parliament/PersonNumber",
        ),
        object=ObservedNode(type=NodeType.ORGANIZATION, label="Muster Holding"),
        validity=ValidityPeriod(valid_from=date(2020, 1, 1)),
        extraction_method=ExtractionMethod.API_STRUCTURED,
        confidence=0.95,
    )


class TestRowProjection:
    def test_observation_row(self) -> None:
        row = _row(_obs())
        assert row["source_id"] == "parliament_odata"
        assert row["predicate"] == "BOARD_MEMBER_OF"
        assert row["subject_key"] == "parliament/PersonNumber=4001"
        assert row["content_key"] == _obs().content_key()
        assert isinstance(row["payload"], dict)

    def test_entity_row(self) -> None:
        eo = EntityObservation(
            source_id="zefix_rest",
            document=DocumentRef.from_content(
                source_id="zefix_rest", uri="https://x", content=b"y"
            ),
            node=ObservedNode(type=NodeType.COMPANY, label="Muster AG"),
            extraction_method=ExtractionMethod.API_STRUCTURED,
            confidence=0.9,
        )
        row = _entity_row(eo)
        assert row["node_type"] == "COMPANY"
        assert row["label"] == "Muster AG"


@pytest.mark.skipif(not os.environ.get("LEDGER_DATABASE_URL"), reason="no live Postgres configured")
def test_live_roundtrip() -> None:
    from sl_ledger.postgres import PostgresLedger, create_schema
    from sqlalchemy import create_engine

    engine = create_engine(os.environ["LEDGER_DATABASE_URL"])
    create_schema(engine)
    ledger = PostgresLedger(engine)
    obs = _obs()
    ledger.append(obs)
    assert ledger.append(obs) is False  # idempotent on content_key
    assert ledger.get(obs.id) is not None
