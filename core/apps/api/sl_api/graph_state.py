"""Builds and caches the canonical graph for the dev API.

For local development the API runs the full in-memory pipeline (ingest fixtures → Tier-1 ledger →
resolve → reconcile → analytics) once at startup. In production the same endpoints would read the
Postgres ledger / Neo4j graph instead; this keeps the dev server runnable with zero infrastructure.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from sl_analytics import AnalyticsReport, compute_all
from sl_ingestion.parliament import ingest_from_fixtures
from sl_ledger import InMemoryLedger, load_ledger
from sl_provenance import EntityObservation
from sl_reconciliation import InMemoryGraphStore, ReconciliationReport, reconcile
from sl_resolution import EntityResolver, InMemoryZefixIndex, ZefixRecord

from sl_api.cache_registry import register_state_resetter

REPO = Path(__file__).resolve().parents[3]
FIXTURES = REPO / "data" / "fixtures" / "parliament"
LIVE_SNAPSHOT = REPO / "data" / "snapshots" / "parliament_live.json"
ZEFIX_UIDS = REPO / "data" / "zefix_uids.json"


def _zefix_resolver() -> EntityResolver | None:
    """Build a resolver pre-loaded with commercial-register UIDs if the offline LINDAS fetch
    (scripts/fetch_zefix_uids.py) has produced data/zefix_uids.json; else None (name-only)."""
    if not ZEFIX_UIDS.exists():
        return None
    try:
        rows = json.loads(ZEFIX_UIDS.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    records = [
        ZefixRecord(uid=r["uid"], name=r["name"], aliases=tuple(r.get("aliases", ())))
        for r in rows
        if r.get("uid") and r.get("name")
    ]
    if not records:
        return None
    return EntityResolver(org_index=InMemoryZefixIndex(records))


@dataclass
class GraphState:
    store: InMemoryGraphStore
    analytics: AnalyticsReport
    report: ReconciliationReport
    source: str
    ledger: InMemoryLedger
    insights: dict[str, Any] = field(default_factory=dict)
    # ``id → EntityObservation`` index built once at construction so the provenance click-through
    # endpoint can resolve an unknown id in O(1) instead of walking ``iter_entities()`` linearly.
    entity_observations_by_id: dict[Any, EntityObservation] = field(default_factory=dict)


@register_state_resetter
def _reset_state() -> None:
    """Drop the cached graph state — registered with the cache registry so the refresh worker can
    invalidate everything from a single place."""
    get_state.cache_clear()


@lru_cache(maxsize=1)
def get_state() -> GraphState:
    """Build the graph once. Prefers a real-data snapshot (data/snapshots/parliament_live.json,
    produced by scripts/ingest_live.py); falls back to synthetic fixtures so the API always runs."""
    if LIVE_SNAPSHOT.exists():
        ledger = load_ledger(LIVE_SNAPSHOT)
        source = "live:parliament_odata"
    else:
        ledger = InMemoryLedger()
        ingest_from_fixtures(ledger, FIXTURES)
        source = "fixtures"
    store = InMemoryGraphStore()
    # If the offline LINDAS fetch has produced UID anchors, reconcile with them so org clusters
    # carry their commercial-register UID (and duplicates sharing a UID collapse); else name-only.
    report = reconcile(ledger, store, resolver=_zefix_resolver())
    analytics = compute_all(store)

    from sl_api.insights import build_insights

    return GraphState(
        store=store,
        analytics=analytics,
        report=report,
        source=source,
        ledger=ledger,
        insights=build_insights(store, analytics),
        entity_observations_by_id={eo.id: eo for eo in ledger.iter_entities()},
    )
