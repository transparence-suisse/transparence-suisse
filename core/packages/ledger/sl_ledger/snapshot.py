"""Serialise / restore the observation ledger as JSON.

Lets a live ingestion run be captured once and replayed deterministically (e.g. so the dev API
serves real data without re-hitting the network). Round-trips through the same immutable
``Observation`` / ``EntityObservation`` models, so a restored ledger is byte-identical in content.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sl_provenance import EntityObservation, Observation

from sl_ledger.memory import InMemoryLedger


def dump_ledger(ledger: InMemoryLedger, path: Path) -> dict[str, int]:
    payload: dict[str, Any] = {
        "version": "0.0.1",
        "entity_observations": [e.model_dump(mode="json") for e in ledger.iter_entities()],
        "observations": [o.model_dump(mode="json") for o in ledger.iter_all()],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=0), encoding="utf-8")
    return {
        "entity_observations": len(payload["entity_observations"]),
        "observations": len(payload["observations"]),
    }


def load_ledger(path: Path) -> InMemoryLedger:
    payload = json.loads(path.read_text(encoding="utf-8"))
    ledger = InMemoryLedger()
    ledger.append_entities(
        EntityObservation.model_validate(e) for e in payload.get("entity_observations", [])
    )
    ledger.append_many(Observation.model_validate(o) for o in payload.get("observations", []))
    return ledger
