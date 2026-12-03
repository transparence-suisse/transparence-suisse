"""In-memory ledger — used by tests and local dry-runs. Same semantics as Postgres."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from uuid import UUID

from sl_provenance import EntityObservation, Observation
from sl_schema import Predicate


class InMemoryLedger:
    """Append-only ledger backed by dicts. Idempotent on ``content_key``."""

    def __init__(self) -> None:
        self._by_id: dict[UUID, Observation] = {}
        self._content_keys: set[str] = set()
        self._entities: dict[UUID, EntityObservation] = {}
        self._entity_keys: set[str] = set()

    def append(self, observation: Observation) -> bool:
        key = observation.content_key()
        if key in self._content_keys:
            return False
        self._content_keys.add(key)
        self._by_id[observation.id] = observation
        return True

    def append_many(self, observations: Iterable[Observation]) -> int:
        return sum(1 for obs in observations if self.append(obs))

    def get(self, observation_id: UUID) -> Observation | None:
        return self._by_id.get(observation_id)

    def iter_all(self) -> Iterator[Observation]:
        yield from self._by_id.values()

    def iter_by_source(self, source_id: str) -> Iterator[Observation]:
        yield from (o for o in self._by_id.values() if o.source_id == source_id)

    def iter_by_predicate(self, predicate: Predicate) -> Iterator[Observation]:
        yield from (o for o in self._by_id.values() if o.predicate is predicate)

    def count(self) -> int:
        return len(self._by_id)

    def append_entity(self, entity: EntityObservation) -> bool:
        key = entity.content_key()
        if key in self._entity_keys:
            return False
        self._entity_keys.add(key)
        self._entities[entity.id] = entity
        return True

    def append_entities(self, entities: Iterable[EntityObservation]) -> int:
        return sum(1 for e in entities if self.append_entity(e))

    def iter_entities(self) -> Iterator[EntityObservation]:
        yield from self._entities.values()

    def iter_entities_by_source(self, source_id: str) -> Iterator[EntityObservation]:
        yield from (e for e in self._entities.values() if e.source_id == source_id)

    def count_entities(self) -> int:
        return len(self._entities)
