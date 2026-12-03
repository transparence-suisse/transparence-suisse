"""Top-level reconciliation: ledger (Tier 1) → resolution → canonical graph (Tier 2).

This is the deterministic, versioned function that ADR 0001 promises: given the same ledger and
the same code version, it produces an identical graph. Run it as often as you like; the store
upserts converge.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sl_ledger import ObservationLedger
from sl_resolution import EntityResolver

from sl_reconciliation.builder import (
    BuildReport,
    _supporting_observations,
    build_edges,
    build_entities,
    enrich_politician_label,
)
from sl_reconciliation.store import GraphStore

VERSION = "0.1.0"


@dataclass
class ReconciliationReport:
    entities: int = 0
    edges: int = 0
    review_items: int = 0
    version: str = VERSION
    dropped_invalid: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)


def reconcile(
    ledger: ObservationLedger,
    store: GraphStore,
    *,
    resolver: EntityResolver | None = None,
    version: str = VERSION,
) -> ReconciliationReport:
    resolver = resolver or EntityResolver()
    resolution = resolver.resolve(ledger)

    support = _supporting_observations(ledger)
    entities = build_entities(resolution.clusters, support)

    build_report = BuildReport()
    edges = build_edges(ledger, resolution, entities, build_report)
    enrich_politician_label(entities, edges)

    store.apply_constraints()
    store.upsert_entities(entities.values())
    store.upsert_edges(edges)

    return ReconciliationReport(
        entities=len(entities),
        edges=len(edges),
        review_items=len(resolution.review_queue),
        version=version,
        dropped_invalid=build_report.dropped_invalid,
        conflicts=build_report.conflicts,
    )
