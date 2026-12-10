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

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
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


RETRIEVED = "_retrieved.json"


def retrieved_on(path: Path) -> datetime | None:
    """The download date of a harvested file, from ``_retrieved.json`` next to it.

    None when the data directory has no such table (test fixtures). A file missing from an existing table
    is an error: a published observation must state when its source was downloaded (the Parliament's terms
    of use require the download date to be visible)."""
    table = path.parent / RETRIEVED
    if not table.is_file():
        return None
    files = json.loads(table.read_text(encoding="utf-8"))["files"]
    if path.name not in files:
        raise KeyError(f"{path.name} has no download date in {table}; add it (release/st_release/retrieved.py)")
    return datetime.combine(date.fromisoformat(files[path.name]["date"]), time(0, 0), tzinfo=UTC)


def doc_for_file(source_id: str, path: Path, record_id: str | None = None) -> DocumentRef:
    """DocumentRef for one record of a harvested file, hashing the file once. The retrieval time is the
    file's download date from ``_retrieved.json``, not the time the ledger is built."""
    key = (source_id, path)
    base = _DOC_CACHE.get(key)
    if base is None:
        base = DocumentRef.from_content(
            source_id=source_id,
            uri=f"harvest/public/data/{path.name}",
            content=path.read_bytes(),
            media_type="application/json",
        )
        when = retrieved_on(path)
        if when is not None:
            base = base.model_copy(update={"retrieved_at": when})
        _DOC_CACHE[key] = base
    return base.model_copy(update={"source_record_id": record_id}) if record_id else base


REGISTRY: dict[str, Adapter] = {}


def register(adapter: Adapter) -> Adapter:
    if adapter.name in REGISTRY:
        raise ValueError(f"adapter {adapter.name!r} registered twice")
    REGISTRY[adapter.name] = adapter
    return adapter
