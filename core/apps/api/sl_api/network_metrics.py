"""Network-shaped insight: bridging organisations and bipartite ego-maps.

Two computations the redesigned visualisations need:

- ``compute_bridges`` — for each organisation, the parliamentarians it connects, their party mix,
  and a **cross-party lift**: how many distinct parties its members span vs how many you'd expect if
  the same number of MPs were drawn at random from the party distribution. lift > 1 means the body
  reaches across party lines *more than chance* (a genuine bridge); lift < 1 means it is more
  partisan than chance (e.g. a party's own foundation). This keeps the visual honest — it emphasises
  surprising structure, not raw volume.
- ``compute_ego`` — the bipartite neighbourhood of one entity: focal → its organisations →
  the other MPs reachable through them. Trivial universal hubs (council/party/group) are excluded so
  the substantive org-mediated ties aren't drowned.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from datetime import date
from typing import Any
from uuid import UUID

from sl_reconciliation import InMemoryGraphStore
from sl_schema import MANDATE_PREDICATES, Lang, NodeType, Predicate

from sl_api.graphutil import BRIDGE_TYPES
from sl_api.graphutil import node_name as _name
from sl_api.graphutil import person_party_map as _person_party


def _normalized_entropy(counts: Counter[str]) -> float:
    total = sum(counts.values())
    if total <= 1 or len(counts) <= 1:
        return 0.0
    h = -sum((c / total) * math.log2(c / total) for c in counts.values())
    return round(h / math.log2(len(counts)), 4)  # 0..1 (1 = perfectly even spread)


def compute_bridges(
    store: InMemoryGraphStore, *, top: int = 18, min_mps: int = 2
) -> list[dict[str, Any]]:
    party = _person_party(store)
    if not party:
        return []
    shares = [c / len(party) for c in Counter(party.values()).values()]

    org_members: dict[UUID, set[UUID]] = {}
    for e in store.edges.values():
        if e.predicate not in MANDATE_PREDICATES:
            continue
        subj, obj = store.get_node(e.subject_id), store.get_node(e.object_id)
        if subj and obj and subj.type is NodeType.PERSON and obj.type in BRIDGE_TYPES:
            org_members.setdefault(e.object_id, set()).add(e.subject_id)

    out: list[dict[str, Any]] = []
    for org_id, members in org_members.items():
        if len(members) < min_mps:
            continue
        parties = Counter(party[m] for m in members if m in party)
        if not parties:
            continue
        k = len(members)
        # Expected number of distinct parties among k random MPs (each party appears with prob
        # 1-(1-share)^k). lift = observed distinct parties / expected.
        expected = sum(1 - (1 - s) ** k for s in shares) or 1.0
        node = store.get_node(org_id)
        out.append(
            {
                "id": str(org_id),
                "name": _name(store, org_id),
                "type": node.type.value if node else "ORGANIZATION",
                "n_mps": k,
                "n_parties": len(parties),
                "party_entropy": _normalized_entropy(parties),
                "lift": round(len(parties) / expected, 3),
                "members": sorted(
                    (
                        {"id": str(m), "name": _name(store, m), "party": party.get(m, "")}
                        for m in members
                    ),
                    key=lambda d: (d["party"], d["name"]),
                ),
            }
        )
    # Rank by reach first, then cross-party lift.
    out.sort(key=lambda d: (d["n_mps"], d["lift"]), reverse=True)
    return out[:top]


def compute_ego(
    store: InMemoryGraphStore, focal_id: str, *, max_orgs: int = 12, max_people: int = 40
) -> dict[str, Any]:
    """Bipartite neighbourhood for ANY entity type — not just persons.

    The view is always: focal in the centre, a ring of "bridges" (substantive 1-hop neighbours),
    and an outer ring of 2-hop people reachable through those bridges. What lives in each ring
    depends on the focal's type:

    - PERSON focal → bridges are organisations / committees they hold mandates in; outer ring is
      other parliamentarians on those bodies.
    - ORG / COMMITTEE focal → bridges are the parliamentarians on it; outer ring is the *other*
      substantive bodies those parliamentarians are tied to.
    - PARTY / COUNCIL / GROUP focal → bridges are members; outer ring is their outside bodies.

    Trivial-hub memberships (party / council / parliamentary group) are excluded so the visual
    foregrounds substantive ties rather than the obvious "everyone shares a chamber" links.
    """
    fid = UUID(focal_id)
    party = _person_party(store)
    focal = store.get_node(fid)
    if focal is None:
        return {"focal": {"id": focal_id, "name": "?", "type": "PERSON", "party": ""},
                "orgs": [], "people": [], "links": []}

    is_person = focal.type is NodeType.PERSON

    # --- ring A: the focal's substantive 1-hop neighbours --------------------------------------
    bridge_conf: dict[UUID, float] = {}
    if is_person:
        # Outgoing mandate edges: person → org/committee.
        for e in store.edges.values():
            if e.predicate not in MANDATE_PREDICATES or e.subject_id != fid:
                continue
            obj = store.get_node(e.object_id)
            if obj and obj.type in BRIDGE_TYPES:
                bridge_conf[e.object_id] = max(bridge_conf.get(e.object_id, 0.0), e.confidence)
    else:
        # Incoming edges: people → focal. The bridges here are the PEOPLE on the body. We treat
        # those people as ring A and walk *their* outside ties to populate ring B.
        bridge_pred = MANDATE_PREDICATES if focal.type in BRIDGE_TYPES else {Predicate.MEMBER_OF}
        for e in store.edges.values():
            if e.predicate not in bridge_pred or e.object_id != fid:
                continue
            subj = store.get_node(e.subject_id)
            if subj and subj.type is NodeType.PERSON:
                bridge_conf[e.subject_id] = max(bridge_conf.get(e.subject_id, 0.0), e.confidence)

    # --- ring B: 2-hop neighbours through ring A -----------------------------------------------
    reach: dict[UUID, set[UUID]] = {bid: set() for bid in bridge_conf}
    for e in store.edges.values():
        if e.predicate not in MANDATE_PREDICATES:
            continue
        if is_person:
            # For PERSON focal: ring A = orgs. Ring B = other PEOPLE on those orgs.
            if e.object_id in reach and e.subject_id != fid:
                subj = store.get_node(e.subject_id)
                if subj and subj.type is NodeType.PERSON:
                    reach[e.object_id].add(e.subject_id)
        else:
            # For non-person focal: ring A = people. Ring B = other substantive ORGS they're on.
            if e.subject_id in reach and e.object_id != fid:
                obj = store.get_node(e.object_id)
                if obj and obj.type in BRIDGE_TYPES:
                    reach[e.subject_id].add(e.object_id)

    top_bridges = sorted(bridge_conf, key=lambda b: len(reach[b]), reverse=True)[:max_orgs]
    outer: dict[UUID, dict[str, Any]] = {}
    links: list[dict[str, Any]] = []
    for bid in top_bridges:
        for nid in list(reach[bid])[:max_people]:
            node = store.get_node(nid)
            if not node:
                continue
            if is_person:
                outer.setdefault(
                    nid,
                    {"id": str(nid), "name": _name(store, nid), "party": party.get(nid, "")},
                )
            else:
                outer.setdefault(
                    nid,
                    {
                        "id": str(nid),
                        "name": _name(store, nid),
                        "party": "",
                        "type": node.type.value,
                    },
                )
            links.append({"source": str(bid), "target": str(nid)})

    def _label_bridge(bid: UUID) -> dict[str, Any]:
        node = store.get_node(bid)
        return {
            "id": str(bid),
            "name": _name(store, bid),
            "type": node.type.value if node else ("ORGANIZATION" if is_person else "PERSON"),
            "reach": len(reach[bid]),
            "confidence": round(bridge_conf[bid], 3),
            # Persons on a body carry party colour; orgs don't. The client uses this to colour the
            # ring A nodes regardless of focal type.
            "party": party.get(bid, "") if not is_person else "",
        }

    return {
        "focal": {
            "id": focal_id,
            "name": _name(store, fid),
            "type": focal.type.value,
            "party": party.get(fid, ""),
        },
        "orgs": [_label_bridge(bid) for bid in top_bridges],
        "people": list(outer.values()),
        "links": links,
    }


def _parse_year(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(str(value)[:4])
    except ValueError:
        return None


def compute_tenure(store: InMemoryGraphStore, *, as_of: date | None = None) -> dict[str, Any]:
    """Seniority of the sitting chamber from dated council-membership records.

    The only temporally-tracked ties in the live data are MEMBER_OF edges to a COUNCIL (a
    parliamentarian's seat). Each sitting member's entry is the earliest such start date; tenure
    runs to ``as_of``. Lobby/board mandates in the interest register carry no dates (a current
    snapshot), so this timeline is deliberately scoped to parliamentary service only.
    """
    today = as_of or date.today()
    party = _person_party(store)

    # person → list of (valid_from year, ongoing?, council name) for their council seats
    seats: dict[UUID, list[tuple[int, bool, str]]] = defaultdict(list)
    for e in store.edges.values():
        if e.predicate is not Predicate.MEMBER_OF:
            continue
        obj = store.get_node(e.object_id)
        if not obj or obj.type is not NodeType.COUNCIL:
            continue
        v = e.temporal.validity
        yr = _parse_year(v.valid_from)
        if yr is None:
            continue
        end_year = _parse_year(v.valid_to)
        ongoing = v.valid_to is None or (end_year is not None and end_year >= today.year)
        seats[e.subject_id].append((yr, ongoing, obj.canonical_name.preferred(Lang.DE) or "?"))

    members: list[dict[str, Any]] = []
    for pid, rows in seats.items():
        if not any(ongoing for _, ongoing, _ in rows):
            continue  # only the sitting chamber (an ongoing seat)
        entered = min(yr for yr, _, _ in rows)
        # current council = the chamber of an ongoing seat with the latest start
        current = max((r for r in rows if r[1]), key=lambda r: r[0])[2]
        node = store.get_node(pid)
        members.append(
            {
                "id": str(pid),
                "name": _name(store, pid),
                "party": party.get(pid, ""),
                "canton": (node.attributes or {}).get("canton") if node else None,
                "council": current,
                "entered": entered,
                "tenure_years": today.year - entered,
            }
        )
    members.sort(key=lambda m: (m["entered"], m["party"], m["name"]))

    # Entry-year cohorts of the sitting chamber, split by party (for a stacked view).
    cohorts: dict[int, Counter[str]] = defaultdict(Counter)
    for m in members:
        cohorts[m["entered"]][m["party"] or "—"] += 1
    cohort_rows = [
        {"year": yr, "parties": dict(sorted(c.items())), "total": sum(c.values())}
        for yr, c in sorted(cohorts.items())
    ]

    tenures = sorted(m["tenure_years"] for m in members)
    median = tenures[len(tenures) // 2] if tenures else 0
    return {
        "as_of": today.isoformat(),
        "disclaimer": (
            "Tenure derives from dated council-membership records. Lobby and board mandates in "
            "the interest register are a current snapshot with no dates, so this timeline covers "
            "parliamentary service only — not when mandates began or ended."
        ),
        "n_members": len(members),
        "median_tenure_years": median,
        "members": members,
        "cohorts": cohort_rows,
    }


def compute_interlock_matrix(
    store: InMemoryGraphStore, *, max_nodes: int = 70, seed: int = 0
) -> dict[str, Any]:
    """MP×MP shared-organisation matrix, rows/cols ordered by community.

    Ordering is the whole point of a matrix view: when MPs are grouped by the community they form
    in the *interlock* graph (who-shares-an-org-with-whom), dense diagonal blocks reveal clusters
    that a node-link diagram buries. Cell weight = number of organisations the pair shares.
    """
    party = _person_party(store)

    # MP → substantive orgs, then org → its MPs → pairwise shared-org weights.
    mp_orgs: dict[UUID, set[UUID]] = defaultdict(set)
    for e in store.edges.values():
        if e.predicate in MANDATE_PREDICATES:
            subj, obj = store.get_node(e.subject_id), store.get_node(e.object_id)
            if subj and obj and subj.type is NodeType.PERSON and obj.type in BRIDGE_TYPES:
                mp_orgs[e.subject_id].add(e.object_id)
    org_members: dict[UUID, set[UUID]] = defaultdict(set)
    for mp, orgs in mp_orgs.items():
        for o in orgs:
            org_members[o].add(mp)

    weight: dict[tuple[UUID, UUID], int] = defaultdict(int)
    adj: dict[UUID, set[UUID]] = defaultdict(set)
    for members in org_members.values():
        ms = sorted(members, key=str)
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                weight[(ms[i], ms[j])] += 1
                adj[ms[i]].add(ms[j])
                adj[ms[j]].add(ms[i])

    nodes = sorted(adj, key=lambda n: len(adj[n]), reverse=True)[:max_nodes]
    nodeset = set(nodes)
    if not nodes:
        return {"nodes": [], "cells": []}

    # Community detection on the interlock subgraph (seeded async label propagation).
    rng = random.Random(seed)  # noqa: S311 — symmetry-breaking, not cryptographic
    label = {n: i for i, n in enumerate(sorted(nodes, key=str))}
    order = list(nodes)
    for _ in range(30):
        rng.shuffle(order)
        changed = False
        for v in order:
            nbrs = [w for w in adj[v] if w in nodeset]
            if not nbrs:
                continue
            counts = Counter(label[w] for w in nbrs)
            top = max(counts.values())
            leaders = sorted(lab for lab, c in counts.items() if c == top)
            choice = label[v] if label[v] in leaders else rng.choice(leaders)
            if choice != label[v]:
                label[v] = choice
                changed = True
        if not changed:
            break

    # Order: biggest community first, then party, then name — so blocks are contiguous.
    comm_order = {c: i for i, (c, _) in enumerate(Counter(label[n] for n in nodes).most_common())}
    ordered = sorted(
        nodes, key=lambda n: (comm_order[label[n]], party.get(n, ""), _name(store, n))
    )
    idx = {n: i for i, n in enumerate(ordered)}
    out_nodes = [
        {
            "id": str(n),
            "name": _name(store, n),
            "party": party.get(n, ""),
            "community": comm_order[label[n]],
        }
        for n in ordered
    ]
    cells: list[dict[str, int]] = []
    for (a, b), w in weight.items():
        if a in idx and b in idx:
            cells.append({"i": idx[a], "j": idx[b], "w": w})
            cells.append({"i": idx[b], "j": idx[a], "w": w})
    return {"nodes": out_nodes, "cells": cells}
