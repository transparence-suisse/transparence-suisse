#!/usr/bin/env python
"""End-to-end demo of the Parliament vertical slice — no external infra required.

Pipeline: load fixtures → Tier-1 ledger → resolve entities → reconcile → Tier-2 graph,
then print a human-readable view that shows every relationship with its supporting evidence.

Run:  PYTHONPATH=... python scripts/run_slice.py
(or with the live API by passing --live, once credentials/network are available)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import REPO
from sl_analytics import compute_all
from sl_ingestion.parliament import ingest_from_fixtures
from sl_ledger import InMemoryLedger
from sl_reconciliation import InMemoryGraphStore, reconcile
from sl_schema import Lang, NodeType

FIXTURES = REPO / "data" / "fixtures" / "parliament"


def main() -> None:
    parser = argparse.ArgumentParser(description="SwissLobby Parliament slice demo")
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    args = parser.parse_args()

    ledger = InMemoryLedger()
    ingest_report = ingest_from_fixtures(ledger, args.fixtures)
    print("== TIER 1: observation ledger ==")
    print(f"  entity observations:       {ledger.count_entities()}")
    print(f"  relationship observations: {ledger.count()}")
    print(f"  rows seen per entity set:  {ingest_report.rows_seen}")

    store = InMemoryGraphStore()
    report = reconcile(ledger, store)
    print("\n== TIER 2: canonical graph ==")
    print(f"  nodes: {report.entities}   edges: {report.edges}   version: {report.version}")
    print(f"  entities pending human review: {report.review_items}")
    if report.dropped_invalid:
        print(f"  dropped (structurally invalid): {len(report.dropped_invalid)}")

    by_type: dict[NodeType, int] = {}
    for n in store.nodes.values():
        by_type[n.type] = by_type.get(n.type, 0) + 1
    print("  nodes by type: " + ", ".join(f"{t.value}={c}" for t, c in sorted(by_type.items())))

    def name(node_id) -> str:  # type: ignore[no-untyped-def]
        n = store.get_node(node_id)
        return n.canonical_name.preferred(Lang.DE) if n else "?"

    # Show one politician profile with fully-sourced ties.
    politician = next(
        (n for n in store.nodes.values() if NodeType.POLITICIAN in n.extra_labels), None
    )
    if politician is not None:
        print(f"\n== PROFILE: {politician.canonical_name.preferred(Lang.DE)} ==")
        print(f"  labels: {sorted(lbl.value for lbl in politician.labels)}")
        print(f"  anchor: {politician.anchor_scheme}={politician.anchor_id}")
        print("  ties (each edge is backed by source observations):")
        for edge in store.edges_for(politician.id):
            other_id = edge.object_id if edge.subject_id == politician.id else edge.subject_id
            other = store.get_node(other_id)
            validity = edge.temporal.validity
            span = f"{validity.valid_from or '…'}→{validity.valid_to or 'now'}"
            print(
                f"    [{edge.predicate.value}] {name(other_id)} "
                f"({other.type.value if other else '?'}) "
                f"conf={edge.confidence:.2f} valid={span} "
                f"evidence×{len(edge.observation_ids)} mode={edge.mode.value}"
            )

    # Descriptive structural analytics (DERIVED — never a judgment).
    analytics = compute_all(store)
    print(f"\n== DESCRIPTIVE STRUCTURAL SIGNALS ({analytics.mode}) ==")
    print("  (structural descriptors only; not indicators of wrongdoing or intent)")
    print("  person co-mandates (parliamentarians sharing an organisation):")
    for il in analytics.person_co_mandates:
        shared = ", ".join(name(s) for s in il.shared)
        print(f"    {name(il.a)} ⇄ {name(il.b)}  via: {shared}")
    print("  committee co-membership:")
    for il in analytics.committee_co_membership:
        shared = ", ".join(name(s) for s in il.shared)
        print(f"    {name(il.a)} ⇄ {name(il.b)}  via: {shared}")
    print("  interlocking organisations (shared mandate holder):")
    for il in analytics.org_interlocks:
        print(f"    {name(il.a)} ⇄ {name(il.b)}  (shared persons: {il.strength})")
    top_deg = sorted(analytics.degree_centrality.items(), key=lambda kv: kv[1], reverse=True)[:3]
    print("  top degree centrality: " + ", ".join(f"{name(i)}={d}" for i, d in top_deg))


if __name__ == "__main__":
    main()
