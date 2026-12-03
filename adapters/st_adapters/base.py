"""Adapter contract: Lobbyrinth-v2 published files -> Tier-1 ledger observations.

Every adapter reads one or more files from ``harvest/public/data`` (the output of the
Node harvesters) and emits immutable ``EntityObservation`` / ``Observation`` records with
full provenance. Adapters never fetch from the network and never write anywhere except
through the returned ``AdapterResult``.

Rules every adapter must follow (enforced in review and, where possible, in tests):
- One ``DocumentRef`` per input file, built with ``doc_for_file`` (content hash included),
  with ``source_record_id`` set to the record's stable id inside that file.
- Prefer stable source keys (``parliament/PersonNumber``, ``zefix/UID``, ``fedlex/ELI`` ...)
  over labels. Set ``source_key`` only when the file really carries such an id.
- Private individuals who are not office holders (badge holders, natural-person donors)
  never become PERSON nodes. Keep them out entirely or keep only a pseudonym the input
  file already uses.
- Records that cannot be mapped are counted in ``skipped`` with a reason; nothing is
  silently dropped.
- Confidence comes from ``base_confidence(get_source(id), method)``; lower it only with a reason.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from sl_provenance import EntityObservation, Observation
from sl_provenance.document import DocumentRef

REPO_ROOT = Path(__file__).resolve().parents[2]
HARVEST_DATA = REPO_ROOT / "harvest" / "public" / "data"


@dataclass
class AdapterResult:
    entities: list[EntityObservation] = field(default_factory=list)
    observations: list[Observation] = field(default_factory=list)
    skipped: Counter[str] = field(default_factory=Counter)

    def skip(self, reason: str) -> None:
        self.skipped[reason] += 1

    def merge(self, other: AdapterResult) -> None:
        self.entities.extend(other.entities)
        self.observations.extend(other.observations)
        self.skipped.update(other.skipped)


@dataclass(frozen=True)
class Adapter:
    """A named mapping from input files to observations."""

    name: str
    inputs: tuple[str, ...]  # file names inside harvest/public/data
    run: Callable[[Path], AdapterResult]  # receives the data directory


_DOC_CACHE: dict[tuple[str, Path], DocumentRef] = {}


def doc_for_file(source_id: str, path: Path, record_id: str | None = None) -> DocumentRef:
    """DocumentRef for one record of a harvested file, hashing the file once."""
    key = (source_id, path)
    base = _DOC_CACHE.get(key)
    if base is None:
        base = DocumentRef.from_content(
            source_id=source_id,
            uri=f"harvest/public/data/{path.name}",
            content=path.read_bytes(),
            media_type="application/json",
        )
        _DOC_CACHE[key] = base
    return base.model_copy(update={"source_record_id": record_id}) if record_id else base


REGISTRY: dict[str, Adapter] = {}


def register(adapter: Adapter) -> Adapter:
    if adapter.name in REGISTRY:
        raise ValueError(f"adapter {adapter.name!r} registered twice")
    REGISTRY[adapter.name] = adapter
    return adapter
