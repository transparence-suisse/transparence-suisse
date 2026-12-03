#!/usr/bin/env python
"""Offline: roll-call voting similarity for a recent window, from the official API.

Writes data/voting.json — an isolated dataset (not in the canonical graph). For a window of
recent roll-call votes it computes, among the sitting members: party cohesion (how often a party
votes together) and the mean agreement per pair of parties. Aggregates only: no pair of named
members is stored. Purely descriptive co-voting structure.

Run:  python scripts/fetch_votes.py [--since 2026-01-01] [--min-shared 30]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import REPO
from sl_ingestion import ODataClient
from sl_ledger import load_ledger
from sl_reconciliation import InMemoryGraphStore, reconcile
from sl_schema import Lang, NodeType, Predicate

SNAPSHOT = REPO / "data" / "snapshots" / "parliament_live.json"
OUT = REPO / "data" / "voting.json"


def _decision(text: str | None) -> int | None:
    if not text:
        return None
    low = text.strip().casefold()
    if low in ("ja", "oui", "sì", "si"):
        return 1
    if low in ("nein", "non", "no"):
        return -1
    return None  # abstention / did not participate → ignored


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-01-01")
    ap.add_argument("--min-shared", type=int, default=30)
    args = ap.parse_args()

    ledger = load_ledger(SNAPSHOT)
    store = InMemoryGraphStore()
    reconcile(ledger, store)
    name: dict[str, str] = {}
    party: dict[str, str] = {}
    for n in store.nodes.values():
        if n.type is NodeType.PERSON and n.anchor_scheme == "parliament/PersonNumber":
            name[n.anchor_id or ""] = n.canonical_name.preferred(Lang.DE) or ""
    for e in store.edges.values():
        if e.predicate is Predicate.MEMBER_OF:
            subj, obj = store.get_node(e.subject_id), store.get_node(e.object_id)
            if subj and obj and obj.type is NodeType.PARTY and subj.anchor_id not in party:
                party[subj.anchor_id or ""] = obj.canonical_name.preferred(Lang.DE) or ""

    client = ODataClient(
        "https://ws.parlament.ch/odata.svc",
        user_agent="SwissLobby-transparency-bot/0.1 (+research)",
        requests_per_second=3.0,
        page_size=1000,
    )
    rows = list(
        client.entities("Voting", language="DE", filter_=f"VoteEnd ge datetime'{args.since}'")
    )
    client.close()
    print(f"ballots since {args.since}: {len(rows)}")

    member_votes: dict[str, dict[str, int]] = defaultdict(dict)
    vote_ids: set[str] = set()
    for r in rows:
        pn = str(r.get("PersonNumber") or "")
        if pn not in name:
            continue
        d = _decision(r.get("DecisionText"))
        if d is None:
            continue
        vid = str(r.get("IdVote") or "")
        member_votes[pn][vid] = d
        vote_ids.add(vid)

    members = sorted(member_votes)
    # Pairwise agreement over shared votes.
    intra: dict[str, list[float]] = defaultdict(list)
    cross: dict[tuple[str, str], list[float]] = defaultdict(list)
    for a, b in combinations(members, 2):
        va, vb = member_votes[a], member_votes[b]
        shared = va.keys() & vb.keys()
        if len(shared) < args.min_shared:
            continue
        agree = sum(1 for v in shared if va[v] == vb[v]) / len(shared)
        pa, pb = party.get(a, ""), party.get(b, "")
        if pa and pa == pb:
            intra[pa].append(agree)
        elif pa and pb:
            cross[tuple(sorted((pa, pb)))].append(agree)
    # Party-pair aggregate: mean agreement over member pairs. No pair of named members is stored.
    party_pairs = sorted(
        ({"party_a": a, "party_b": b, "agreement": round(sum(xs) / len(xs), 3), "member_pairs": len(xs)}
         for (a, b), xs in cross.items() if len(xs) >= 20),
        key=lambda d: d["agreement"], reverse=True,
    )

    party_cohesion = sorted(
        ({"party": p, "cohesion": round(sum(xs) / len(xs), 3), "pairs": len(xs)}
         for p, xs in intra.items() if xs),
        key=lambda d: d["cohesion"], reverse=True,
    )

    OUT.write_text(json.dumps({
        "since": args.since,
        "votes_analyzed": len(vote_ids),
        "members_analyzed": len(members),
        "min_shared": args.min_shared,
        "party_cohesion": party_cohesion,
        "party_pair_agreement": party_pairs[:60],
    }, ensure_ascii=False, indent=1))
    print(f"votes={len(vote_ids)} members={len(members)} → {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
