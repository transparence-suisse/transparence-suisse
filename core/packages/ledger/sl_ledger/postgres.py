"""Postgres-backed observation ledger (Tier 1).

The full immutable ``Observation`` is stored as JSONB; the columns alongside it are denormalised
projections purely for indexing/filtering. Append-only is enforced in code (no update/delete) and
reinforced by a UNIQUE constraint on ``content_key`` with ``ON CONFLICT DO NOTHING`` for idempotent
incremental ingestion.

Requires the ``postgres`` extra: ``pip install sl-ledger[postgres]``.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any
from uuid import UUID

from sl_provenance import EntityObservation, Observation
from sl_schema import Predicate
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    MetaData,
    Select,
    String,
    Table,
    Text,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.engine import Engine

_metadata = MetaData()

observations = Table(
    "observations",
    _metadata,
    Column("id", String(36), primary_key=True),
    Column("content_key", Text, nullable=False, unique=True, index=True),
    Column("source_id", Text, nullable=False, index=True),
    Column("predicate", Text, nullable=False, index=True),
    Column("subject_key", Text, index=True),
    Column("object_key", Text, index=True),
    Column("document_uri", Text),
    Column("document_sha256", Text),
    Column("source_record_id", Text),
    Column("valid_from", Date),
    Column("valid_to", Date),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    Column("confidence", Float, nullable=False),
    Column("extraction_method", Text, nullable=False),
    Column("mode", Text, nullable=False),
    Column("payload", JSONB, nullable=False),
)


entity_observations = Table(
    "entity_observations",
    _metadata,
    Column("id", String(36), primary_key=True),
    Column("content_key", Text, nullable=False, unique=True, index=True),
    Column("source_id", Text, nullable=False, index=True),
    Column("node_type", Text, nullable=False, index=True),
    Column("node_key", Text, index=True),
    Column("label", Text),
    Column("valid_from", Date),
    Column("valid_to", Date),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    Column("confidence", Float, nullable=False),
    Column("extraction_method", Text, nullable=False),
    Column("payload", JSONB, nullable=False),
)


def create_schema(engine: Engine) -> None:
    """Create the ledger tables + indexes if they do not exist."""
    _metadata.create_all(engine)


def _entity_row(eo: EntityObservation) -> dict[str, object]:
    payload = eo.model_dump(mode="json")
    return {
        "id": str(eo.id),
        "content_key": eo.content_key(),
        "source_id": eo.source_id,
        "node_type": eo.node.type.value,
        "node_key": _node_key(payload["node"]),
        "label": eo.node.label,
        "valid_from": eo.validity.valid_from,
        "valid_to": eo.validity.valid_to,
        "recorded_at": payload["document"]["retrieved_at"],
        "confidence": eo.confidence,
        "extraction_method": eo.extraction_method.value,
        "payload": payload,
    }


def _node_key(node_dump: dict[str, object]) -> str:
    scheme = node_dump.get("source_key_scheme")
    key = node_dump.get("source_key")
    if scheme and key:
        return f"{scheme}={key}"
    return f"{node_dump.get('type')}:{node_dump.get('label')}"


def _row(obs: Observation) -> dict[str, object]:
    payload = obs.model_dump(mode="json")
    return {
        "id": str(obs.id),
        "content_key": obs.content_key(),
        "source_id": obs.source_id,
        "predicate": obs.predicate.value,
        "subject_key": _node_key(payload["subject"]),
        "object_key": _node_key(payload["object"]),
        "document_uri": obs.document.uri,
        "document_sha256": obs.document.content_sha256,
        "source_record_id": obs.document.source_record_id,
        "valid_from": obs.validity.valid_from,
        "valid_to": obs.validity.valid_to,
        "recorded_at": payload["document"]["retrieved_at"],
        "confidence": obs.confidence,
        "extraction_method": obs.extraction_method.value,
        "mode": obs.mode.value,
        "payload": payload,
    }


class PostgresLedger:
    """Append-only ledger over a SQLAlchemy Engine. Implements ``ObservationLedger``."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def append(self, observation: Observation) -> bool:
        stmt = (
            insert(observations)
            .values(**_row(observation))
            .on_conflict_do_nothing(index_elements=["content_key"])
        )
        with self._engine.begin() as conn:
            result = conn.execute(stmt)
            return bool(result.rowcount)

    def append_many(self, obs: Iterable[Observation]) -> int:
        rows = [_row(o) for o in obs]
        if not rows:
            return 0
        stmt = insert(observations).on_conflict_do_nothing(index_elements=["content_key"])
        with self._engine.begin() as conn:
            result = conn.execute(stmt, rows)
            return int(result.rowcount or 0)

    def get(self, observation_id: UUID) -> Observation | None:
        stmt = select(observations.c.payload).where(observations.c.id == str(observation_id))
        with self._engine.connect() as conn:
            row = conn.execute(stmt).first()
        return Observation.model_validate(row[0]) if row else None

    def _iter(self, stmt: Select[Any]) -> Iterator[Observation]:
        with self._engine.connect() as conn:
            for (payload,) in conn.execute(stmt):
                yield Observation.model_validate(payload)

    def iter_all(self) -> Iterator[Observation]:
        yield from self._iter(select(observations.c.payload))

    def iter_by_source(self, source_id: str) -> Iterator[Observation]:
        yield from self._iter(
            select(observations.c.payload).where(observations.c.source_id == source_id)
        )

    def iter_by_predicate(self, predicate: Predicate) -> Iterator[Observation]:
        yield from self._iter(
            select(observations.c.payload).where(observations.c.predicate == predicate.value)
        )

    def count(self) -> int:
        from sqlalchemy import func

        with self._engine.connect() as conn:
            return int(conn.execute(select(func.count()).select_from(observations)).scalar_one())

    def append_entity(self, entity: EntityObservation) -> bool:
        stmt = (
            insert(entity_observations)
            .values(**_entity_row(entity))
            .on_conflict_do_nothing(index_elements=["content_key"])
        )
        with self._engine.begin() as conn:
            return bool(conn.execute(stmt).rowcount)

    def append_entities(self, entities: Iterable[EntityObservation]) -> int:
        rows = [_entity_row(e) for e in entities]
        if not rows:
            return 0
        stmt = insert(entity_observations).on_conflict_do_nothing(index_elements=["content_key"])
        with self._engine.begin() as conn:
            return int(conn.execute(stmt, rows).rowcount or 0)

    def _iter_entities(self, stmt: Select[Any]) -> Iterator[EntityObservation]:
        with self._engine.connect() as conn:
            for (payload,) in conn.execute(stmt):
                yield EntityObservation.model_validate(payload)

    def iter_entities(self) -> Iterator[EntityObservation]:
        yield from self._iter_entities(select(entity_observations.c.payload))

    def iter_entities_by_source(self, source_id: str) -> Iterator[EntityObservation]:
        yield from self._iter_entities(
            select(entity_observations.c.payload).where(
                entity_observations.c.source_id == source_id
            )
        )

    def count_entities(self) -> int:
        from sqlalchemy import func

        with self._engine.connect() as conn:
            return int(
                conn.execute(select(func.count()).select_from(entity_observations)).scalar_one()
            )
