#!/usr/bin/env python
"""Offline: aggregate legislative activity for the current legislature, from the official API.

Writes data/legislative.json, a compact, isolated dataset (NOT folded into the canonical graph,
so it never distorts or slows the org-network analytics). It records, over all sitting members,
how many pieces of business were authored / co-signed and how they split by topic (sector,
classified from the title) and type. No member is named and no per-member count is stored:
persons are neither scored nor ranked.

Run:  python scripts/fetch_business.py [--since 2023-12-01]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import REPO
from sl_analytics.sector import classify_sector
from sl_ingestion import ODataClient
from sl_ingestion.parliament.mappers import classify_business_role
from sl_ledger import load_ledger
from sl_reconciliation import InMemoryGraphStore, reconcile
from sl_schema import Lang, NodeType, Predicate

SNAPSHOT = REPO / "data" / "snapshots" / "parliament_live.json"
OUT = REPO / "data" / "legislative.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2023-12-01", help="ISO date: start of the window")
    args = ap.parse_args()

    ledger = load_ledger(SNAPSHOT)
    store = InMemoryGraphStore()
    reconcile(ledger, store)
    active: dict[str, str] = {}
    for n in store.nodes.values():
        if n.type is NodeType.PERSON and n.anchor_scheme == "parliament/PersonNumber":
            active[n.anchor_id or ""] = n.canonical_name.preferred(Lang.DE) or ""

    client = ODataClient(
        "https://ws.parlament.ch/odata.svc",
        user_agent="SwissLobby-transparency-bot/0.1 (+research)",
        requests_per_second=3.0,
        page_size=500,
    )
    flt = f"BusinessSubmissionDate ge datetime'{args.since}'"
    rows = list(client.entities("BusinessRole", language="DE", filter_=flt))
    client.close()
    print(f"BusinessRole rows since {args.since}: {len(rows)}")

    per: dict[str, dict] = {
        pn: {"authored": 0, "cosigned": 0, "types": Counter(), "sectors": Counter(), "recent": []}
        for pn in active
    }

    for r in rows:
        pn = str(r.get("MemberCouncilNumber") or "")
        if pn not in active:
            continue
        pred = classify_business_role(r.get("RoleName"))
        if pred is None:
            continue
        title = str(r.get("BusinessTitle") or "")
        btype = str(r.get("BusinessTypeName") or "")
        sector = classify_sector(title)
        rec = per[pn]
        if pred is Predicate.AUTHORED:
            rec["authored"] += 1
        else:
            rec["cosigned"] += 1
        if btype:
            rec["types"][btype] += 1
        if sector:
            rec["sectors"][sector.value] += 1
        if len(rec["recent"]) < 8 and title:
            rec["recent"].append(
                {"title": title, "type": btype, "role": pred.value,
                 "sector": sector.value if sector else None}
            )

    members_out = {
        pn: {
            "authored": d["authored"],
            "cosigned": d["cosigned"],
            "types": dict(d["types"].most_common()),
            "sectors": dict(d["sectors"].most_common()),
            "recent": d["recent"],
        }
        for pn, d in per.items()
        if d["authored"] or d["cosigned"]
    }
    # Aggregates only: sponsorships per sector and per type.
    sectors: Counter[str] = Counter()
    types: Counter[str] = Counter()
    for m in members_out.values():
        sectors.update(m["sectors"])
        types.update(m["types"])
    OUT.write_text(
        json.dumps(
            {
                "since": args.since,
                "members_with_activity": len(members_out),
                "authored_total": sum(m["authored"] for m in members_out.values()),
                "cosigned_total": sum(m["cosigned"] for m in members_out.values()),
                "sectors": dict(sectors.most_common()),
                "types": dict(types.most_common()),
                "note": "Aggregates over all members; counts are sponsorships (one item co-signed by several "
                "members counts once per member). No member is named and no per-member count is kept.",
            },
            ensure_ascii=False,
            indent=1,
        )
    )
    active_authors = len(members_out)
    print(f"members with activity: {active_authors}/{len(active)} → {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
