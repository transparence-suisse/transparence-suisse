#!/usr/bin/env python
"""End-to-end live ingest: real data from ws.parlament.ch → reproducible snapshot the API serves.

Pulls the current parliament (active members, committee seats, interest declarations); optionally
adds bounded historical mandates and the most-recent N roll-call votes; runs the data-quality
canary, entity resolution, reconciliation, and the descriptive analytics pass; writes the snapshot.

The snapshot drives ``data/snapshots/parliament_live.json`` and the local dev API. Votes folded into the ledger here unlock ``/api/correlation`` (voting ↔ shared
affiliation, party-controlled); without them the endpoint falls back to "no data".

Run:
    python scripts/ingest_live.py                          # current parliament only
    python scripts/ingest_live.py --votes 30               # + the 30 most recent roll-call votes
    python scripts/ingest_live.py --history 400 --votes 30 # + bounded historical mandates
    python scripts/ingest_live.py --er-eval                # also print ER calibration on gold set
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from datetime import date

from _bootstrap import REPO
from sl_analytics import (
    compute_all,
    interlock_significance,
    sector_exposure,
)
from sl_ingestion import ODataClient
from sl_ingestion.parliament import (
    ingest_history,
    ingest_parliament_live,
    ingest_recent_votes,
)
from sl_ingestion.quality import check_output, has_errors
from sl_ledger import InMemoryLedger, dump_ledger
from sl_reconciliation import (
    InMemoryGraphStore,
    active_edges_as_of,
    graph_digest,
    reconcile,
)
from sl_resolution import EntityResolver, calibrate_threshold, load_gold_pairs
from sl_schema import Lang

SNAPSHOT = REPO / "data" / "snapshots" / "parliament_live.json"
GOLD = REPO / "data" / "fixtures" / "resolution" / "gold_pairs.json"
PARLIAMENT_ODATA = "https://ws.parlament.ch/odata.svc"


def _line(title: str) -> None:
    print(f"\n{'=' * 4} {title} {'=' * 4}")


def _name(store: InMemoryGraphStore, nid) -> str:  # type: ignore[no-untyped-def]
    n = store.get_node(nid)
    return (n.canonical_name.preferred(Lang.DE) or "?") if n else "?"


def main() -> None:
    ap = argparse.ArgumentParser(description="Ingest live Swiss Parliament data")
    ap.add_argument("--max-members", type=int, default=None, help="cap active members (debug)")
    ap.add_argument("--history", type=int, default=0,
                    help="bounded historical-mandate rows to include (0 = skip)")
    ap.add_argument("--votes", type=int, default=0,
                    help="N most recent roll-call votes to fold into the ledger (0 = skip)")
    ap.add_argument("--er-eval", action="store_true",
                    help="run ER calibration on the gold-pair fixture and print metrics")
    args = ap.parse_args()

    client = ODataClient(
        PARLIAMENT_ODATA,
        user_agent="SwissLobby-transparency-bot/0.1 (+contact@example.org)",
        requests_per_second=3.0,
        page_size=500,
    )
    ledger = InMemoryLedger()
    print(f"Fetching live data from {PARLIAMENT_ODATA} …")
    cur = ingest_parliament_live(ledger, client=client, max_members=args.max_members)
    hist = (
        ingest_history(ledger, client=client, max_records=args.history)
        if args.history > 0
        else None
    )
    votes = (
        ingest_recent_votes(ledger, client=client, limit=args.votes)
        if args.votes > 0
        else None
    )
    client.close()

    _line("TIER 1 — observation ledger (live)")
    print(f"  current rows: {cur.rows_seen}")
    if hist:
        print(f"  historical rows: {hist.rows_seen}")
    if votes:
        print(f"  voting rows: {votes.rows_seen}")
    print(f"  entity observations: {ledger.count_entities()}   relationships: {ledger.count()}")

    _line("DATA-QUALITY CANARY")
    merged_rows: dict[str, int] = dict(cur.rows_seen)
    merged_obs: dict[str, int] = dict(cur.obs_per_set)
    for extra in (hist, votes):
        if extra is None:
            continue
        for es, n in extra.rows_seen.items():
            merged_rows[es] = merged_rows.get(es, 0) + n
        for es, n in extra.obs_per_set.items():
            merged_obs[es] = merged_obs.get(es, 0) + n
    issues = []
    for es, n in merged_rows.items():
        issues += check_output(es, rows_seen=n, observations_produced=merged_obs.get(es, 0))
    print(f"  status: {'OK ✓' if not has_errors(issues) else 'ERRORS'}")
    for i in issues:
        print(f"    [{i.severity}] {i.entity_set}: {i.message}")

    written = dump_ledger(ledger, SNAPSHOT)
    print(f"  snapshot → {SNAPSHOT.relative_to(REPO)} ({written})")

    _line("ENTITY RESOLUTION")
    resolver = EntityResolver()
    resolution = resolver.resolve(ledger)
    print(f"  canonical entities: {len(resolution.clusters)}")
    print(f"  pending human review: {len(resolution.review_queue)}")

    store = InMemoryGraphStore()
    recon = reconcile(ledger, store, resolver=resolver)
    by_type: dict[str, int] = {}
    for n in store.nodes.values():
        by_type[n.type.value] = by_type.get(n.type.value, 0) + 1

    _line("TIER 2 — canonical graph")
    print(f"  nodes: {recon.entities}   edges: {recon.edges}   conflicts: {len(recon.conflicts)}")
    print("  by type: " + ", ".join(f"{t}={c}" for t, c in sorted(by_type.items())))
    print(f"  reproducibility digest: {graph_digest(store.nodes, store.edges)[:16]}…")
    asof_2010 = len(active_edges_as_of(store.edges, date(2010, 1, 1)))
    asof_now = len(active_edges_as_of(store.edges, date.today()))
    print(f"  edges valid as-of 2010-01-01: {asof_2010}  ·  today: {asof_now}")

    analytics = compute_all(store)
    _line("ANALYTICS — interlocking directorates (descriptive)")
    ranked = sorted(analytics.person_co_mandates, key=lambda il: il.strength, reverse=True)
    for il in ranked[:8]:
        shared = ", ".join(_name(store, s) for s in il.shared)
        print(f"  {_name(store, il.a)} ⇄ {_name(store, il.b)}  via {shared}")

    _line("ANALYTICS — interlock significance (null model)")
    sig = interlock_significance(store, iterations=60, seed=0)
    print(f"  {sig.as_dict()}")

    _line("ANALYTICS — sector exposure")
    sec = sector_exposure(store)
    totals: dict[str, int] = {}
    for exp in sec.person_exposure.values():
        for s, n in exp.items():
            totals[s] = totals.get(s, 0) + n
    print(f"  orgs classified: {sec.classified} (unknown {sec.unknown})")
    print("  top sectors by MP mandate count: " + ", ".join(
        f"{s}={n}" for s, n in sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:8]
    ))

    _line("ANALYTICS — mandate concentration (top)")
    top_conc = sorted(
        analytics.mandate_concentration.items(), key=lambda kv: kv[1], reverse=True
    )[:5]
    for pid, n in top_conc:
        print(f"  {_name(store, pid)}: {n} org mandates")

    if args.er_eval:
        _line("ENTITY-RESOLUTION QUALITY (gold set)")
        t, m = calibrate_threshold(load_gold_pairs(GOLD))
        print(f"  best threshold {t:.2f} → {m.as_dict()}")


if __name__ == "__main__":
    main()
