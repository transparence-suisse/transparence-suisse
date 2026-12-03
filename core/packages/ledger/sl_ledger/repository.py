"""The observation ledger interface.

The ledger is **append-only**: there is no update or delete. Corrections and retractions are
themselves new observations (``Observation.retracts``). This is what guarantees Tier 2 can be
rebuilt identically from Tier 1 at any time.

``append`` is idempotent on ``Observation.content_key()`` so re-running ingestion never
duplicates facts — making incremental ingestion safe.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Protocol, runtime_checkable
from uuid import UUID

from sl_provenance import EntityObservation, Observation
from sl_schema import Predicate


@runtime_checkable
class ObservationLedger(Protocol):
    """Append-only store of immutable observations (relationships *and* entities)."""

    # --- relationship observations (edges) ---
    def append(self, observation: Observation) -> bool:
        """Persist one relationship observation. Returns True if newly stored, False if a fact
        with the same ``content_key`` already existed (idempotent no-op)."""
        ...

    def append_many(self, observations: Iterable[Observation]) -> int:
        """Persist many; returns the count of newly stored (non-duplicate) observations."""
        ...

    def get(self, observation_id: UUID) -> Observation | None: ...

    def iter_all(self) -> Iterator[Observation]: ...

    def iter_by_source(self, source_id: str) -> Iterator[Observation]: ...

    def iter_by_predicate(self, predicate: Predicate) -> Iterator[Observation]: ...

    def count(self) -> int: ...

    # --- entity observations (nodes) ---
    def append_entity(self, entity: EntityObservation) -> bool: ...

    def append_entities(self, entities: Iterable[EntityObservation]) -> int: ...

    def iter_entities(self) -> Iterator[EntityObservation]: ...

    def iter_entities_by_source(self, source_id: str) -> Iterator[EntityObservation]: ...

    def count_entities(self) -> int: ...
