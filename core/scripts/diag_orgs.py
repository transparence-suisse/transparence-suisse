#!/usr/bin/env python
"""Diagnostic: measure organisation fragmentation in the live graph.

Answers the question that decides the densification strategy: is the interlock graph sparse
because (a) orgs that should be ONE node are split across name variants, or (b) MPs genuinely
declare mostly-distinct orgs? Prints org cluster stats, suspected duplicate name variants that did
NOT merge, and the MP-interlock degree distribution.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import REPO
from sl_ledger import load_ledger
from sl_reconciliation import InMemoryGraphStore, reconcile
from sl_resolution.text import normalize_org
from sl_schema import ORG_TYPES, Lang, NodeType, Predicate

SNAPSHOT = REPO / "data" / "snapshots" / "parliament_live.json"
MANDATE = {
    Predicate.BOARD_MEMBER_OF,
    Predicate.HAS_MANDATE_IN,
    Predicate.CONSULTANT_FOR,
    Predicate.MEMBER_OF,
    Predicate.PARTICIPATES_IN,
    Predicate.SHAREHOLDER_OF,
}
TRIVIAL = {NodeType.COUNCIL, NodeType.PARTY, NodeType.PARLIAMENTARY_GROUP}


def main() -> None:
    ledger = load_ledger(SNAPSHOT)
    store = InMemoryGraphStore()
    reconcile(ledger, store)

    orgs = {
        nid: n
        for nid, n in store.nodes.items()
        if n.type in ORG_TYPES and n.type not in TRIVIAL
    }
    persons = {nid: n for nid, n in store.nodes.items() if n.type is NodeType.PERSON}
    otypes = sorted({o.type.value for o in orgs.values()})
    print(f"persons={len(persons)}  bridge-orgs={len(orgs)}  (types={otypes})")

    # members per org via mandate edges
    members: dict[str, set[str]] = defaultdict(set)
    for e in store.edges.values():
        if e.predicate in MANDATE:
            subj, obj = store.get_node(e.subject_id), store.get_node(e.object_id)
            if subj and obj and obj.id in orgs and subj.type is NodeType.PERSON:
                members[str(obj.id)].add(str(subj.id))

    sizes = sorted((len(v) for v in members.values()), reverse=True)
    hist: dict[int, int] = defaultdict(int)
    for s in sizes:
        hist[s] += 1
    print(f"\norgs with >=1 MP: {len(members)}")
    print(f"  size histogram (members→#orgs): {dict(sorted(hist.items()))}")
    print(f"  orgs with >=2 MPs (can create an interlock): {sum(1 for s in sizes if s >= 2)}")

    # interlock degree: how many distinct co-members each MP reaches through shared orgs
    co: dict[str, set[str]] = defaultdict(set)
    pairs_w: dict[tuple[str, str], int] = defaultdict(int)
    for org_members in members.values():
        ms = sorted(org_members)
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                co[ms[i]].add(ms[j])
                co[ms[j]].add(ms[i])
                pairs_w[(ms[i], ms[j])] += 1
    deg = sorted((len(v) for v in co.values()), reverse=True)
    weights: dict[int, int] = defaultdict(int)
    for w in pairs_w.values():
        weights[w] += 1
    print(f"\ninterlock graph: MPs with >=1 tie={len(co)}  edges={len(pairs_w)}")
    print(f"  pair-weight histogram (shared-orgs→#pairs): {dict(sorted(weights.items()))}")
    if deg:
        print(f"  degree: max={deg[0]} median={deg[len(deg)//2]}")

    # FRAGMENTATION PROBE: org clusters with near-identical normalized names but kept separate
    norm_groups: dict[str, list[str]] = defaultdict(list)
    name_of: dict[str, str] = {}
    for nid, o in orgs.items():
        nm = o.canonical_name.preferred(Lang.DE) or o.canonical_name.preferred() or "?"
        name_of[str(nid)] = nm
        norm_groups[normalize_org(nm)].append(str(nid))
    exact_dupes = {k: v for k, v in norm_groups.items() if len(v) > 1}
    print(f"\nexact normalized-name collisions still separate: {len(exact_dupes)}")
    for k, v in list(exact_dupes.items())[:10]:
        print(f"  '{k}' ← {[name_of[i] for i in v]}")

    # near-duplicate probe (token-set ratio over normalized names), capped for runtime
    names = [(str(nid), normalize_org(name_of[str(nid)])) for nid in orgs]
    near: list[tuple[str, str, float]] = []
    LIMIT = 600  # only probe the first N to bound O(n^2)
    sub = names[:LIMIT]
    for a in range(len(sub)):
        for b in range(a + 1, len(sub)):
            na, nb = sub[a][1], sub[b][1]
            if not na or not nb or na == nb:
                continue
            r = SequenceMatcher(None, na, nb).ratio()
            if r >= 0.86:
                near.append((name_of[sub[a][0]], name_of[sub[b][0]], r))
    near.sort(key=lambda x: -x[2])
    print(f"\nnear-duplicate org name pairs (ratio>=0.86, first {LIMIT} orgs): {len(near)}")
    for a, b, r in near[:20]:
        print(f"  {r:.2f}  '{a}'  ~  '{b}'")


if __name__ == "__main__":
    main()
