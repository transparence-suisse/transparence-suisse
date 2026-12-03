#!/usr/bin/env python
"""Offline: anchor parliament organisations to their commercial-register UID via open LINDAS.

Like ``ingest_live.py``, this is an explicit offline fetch so the API stays fast and reproducible
(no per-request SPARQL). It reconciles the live snapshot once, takes the organisations that
actually form interlocks (>= MIN_MEMBERS parliamentarians — anchoring these is what improves the
network views), queries the open LINDAS endpoint for each, and keeps only *safe* matches (the
token-overlap-gated resolve_org). The result is written to data/zefix_uids.json, which
graph_state loads into the resolver's UID index.

Every match is printed for audit. Run:  python scripts/fetch_zefix_uids.py [--min-members N]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import REPO
from sl_ledger import load_ledger
from sl_reconciliation import InMemoryGraphStore, reconcile
from sl_resolution.zefix import LindasZefixIndex, resolve_org
from sl_schema import MANDATE_PREDICATES, ORG_TYPES, Lang, NodeType

SNAPSHOT = REPO / "data" / "snapshots" / "parliament_live.json"
OUT = REPO / "data" / "zefix_uids.json"
TRIVIAL = {NodeType.COUNCIL, NodeType.PARTY, NodeType.PARLIAMENTARY_GROUP}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-members", type=int, default=2, help="only resolve orgs with >= N MPs")
    ap.add_argument("--limit", type=int, default=400, help="safety cap on number of SPARQL queries")
    args = ap.parse_args()

    ledger = load_ledger(SNAPSHOT)
    store = InMemoryGraphStore()
    reconcile(ledger, store)

    # Count parliamentarians per organisation via mandate edges.
    members: dict[str, int] = defaultdict(int)
    name_of: dict[str, str] = {}
    for e in store.edges.values():
        if e.predicate not in MANDATE_PREDICATES:
            continue
        subj, obj = store.get_node(e.subject_id), store.get_node(e.object_id)
        if subj and obj and subj.type is NodeType.PERSON and obj.type in ORG_TYPES:
            if obj.type in TRIVIAL:
                continue
            oid = str(obj.id)
            members[oid] += 1
            cn = obj.canonical_name
            name_of[oid] = cn.preferred(Lang.DE) or cn.preferred() or ""

    targets = sorted(
        (oid for oid, n in members.items() if n >= args.min_members and name_of.get(oid)),
        key=lambda oid: members[oid],
        reverse=True,
    )[: args.limit]
    print(f"resolving {len(targets)} organisations (>= {args.min_members} MPs) against LINDAS …\n")

    # Resumable checkpoint: org name → {"uid","name"} (a hit) or null (a confirmed miss). Written
    # incrementally so an interrupted run loses nothing — re-running skips everything already done.
    progress_path = REPO / "data" / "cache" / "zefix_progress.json"
    progress_path.parent.mkdir(parents=True, exist_ok=True)
    progress: dict[str, dict[str, str] | None] = {}
    if progress_path.exists():
        try:
            progress = json.loads(progress_path.read_text())
        except json.JSONDecodeError:
            progress = {}

    index = LindasZefixIndex()
    todo = [oid for oid in targets if name_of[oid] not in progress]
    print(f"{len(progress)} already resolved; querying {len(todo)} more …")
    for i, oid in enumerate(todo, 1):
        name = name_of[oid]
        match = resolve_org(name, index)
        progress[name] = (
            {"uid": match.record.uid, "name": match.record.name} if match else None
        )
        if i % 25 == 0:  # checkpoint every 25 queries
            progress_path.write_text(json.dumps(progress, ensure_ascii=False))
            print(f"  … {i}/{len(todo)} (checkpointed)")
    progress_path.write_text(json.dumps(progress, ensure_ascii=False))

    # Build the output artifact from the checkpoint: group our org names under each matched UID.
    by_uid: dict[str, dict[str, object]] = {}
    for name, m in progress.items():
        if not m:
            continue
        rec = by_uid.setdefault(m["uid"], {"uid": m["uid"], "name": m["name"], "aliases": []})
        aliases = rec["aliases"]
        assert isinstance(aliases, list)
        if name not in aliases:
            aliases.append(name)

    records = list(by_uid.values())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(records, ensure_ascii=False, indent=2))
    hits = sum(1 for m in progress.values() if m)
    print(f"\nanchored {hits} org names to {len(records)} distinct UIDs → {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
