#!/usr/bin/env python
"""Offline: match sitting members to an openly-licensed portrait on Wikimedia Commons.

Like the Zefix fetch, this is an explicit offline step that writes a committed artifact
(data/mp_photos.json) so the API serves photos with zero per-request network. Source is
Wikidata → Wikimedia Commons (CC-licensed, with a file page we link for attribution),
matched to our members by exact normalized name. Members without a Commons portrait are
simply left without a photo — honest, no placeholder guessing.

Credit: portraits via Wikimedia Commons (see each photo's file page for author + licence).
Run:  python scripts/fetch_photos.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Wire workspace packages onto sys.path. Importing _bootstrap has the side-effect we need.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import httpx
from _bootstrap import REPO
from sl_ledger import load_ledger
from sl_reconciliation import InMemoryGraphStore, reconcile
from sl_resolution.text import jaro_winkler, normalize_person
from sl_schema import Lang, NodeType

SNAPSHOT = REPO / "data" / "snapshots" / "parliament_live.json"
OUT = REPO / "data" / "mp_photos.json"
WDQS = "https://query.wikidata.org/sparql"
UA = "SwissLobby-transparency/0.1 (open-source research; credits Wikimedia Commons)"

# Current members of the Swiss National Council / Council of States (Wikidata position items),
# held with no end date, that carry a portrait image (P18).
QUERY = """
SELECT ?personLabel ?image ?person WHERE {
  VALUES ?pos { wd:Q18510612 wd:Q18510613 }
  ?person p:P39 ?st . ?st ps:P39 ?pos .
  FILTER NOT EXISTS { ?st pq:P582 ?end }
  ?person wdt:P18 ?image .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "de,fr,it". }
}
"""


def main() -> None:
    ledger = load_ledger(SNAPSHOT)
    store = InMemoryGraphStore()
    reconcile(ledger, store)
    # Our members keyed by normalized name → PersonNumber.
    members: dict[str, tuple[str, str]] = {}
    for n in store.nodes.values():
        if n.type is NodeType.PERSON and n.anchor_scheme == "parliament/PersonNumber":
            nm = n.canonical_name.preferred(Lang.DE) or n.canonical_name.preferred() or ""
            if nm:
                members[normalize_person(nm)] = (n.anchor_id or "", nm)
    print(f"members to match: {len(members)}")

    resp = httpx.get(
        WDQS, params={"query": QUERY, "format": "json"}, headers={"User-Agent": UA}, timeout=90
    )
    resp.raise_for_status()
    rows = resp.json()["results"]["bindings"]
    print(f"Wikidata rows with portrait: {len(rows)}")
    candidates = [
        (normalize_person(b.get("personLabel", {}).get("value", "")),
         b.get("image", {}).get("value", "").replace("http://", "https://"),
         b.get("person", {}).get("value", "").rsplit("/", 1)[-1])
        for b in rows
        if b.get("image", {}).get("value")
    ]

    def record(pn: str, name: str, image: str, qid: str) -> dict[str, str]:
        return {
            "person_number": pn, "name": name, "photo_url": image,
            "source": "Wikimedia Commons", "wikidata": f"https://www.wikidata.org/wiki/{qid}",
        }

    out: dict[str, dict[str, str]] = {}
    # Pass 1 — exact normalized-name match.
    cand_by_key = {key: (image, qid) for key, image, qid in candidates if key}
    for key, (pn, name) in members.items():
        if key in cand_by_key:
            out[pn] = record(pn, name, *cand_by_key[key])

    # Pass 2 — precision-gated fuzzy match (Jaro–Winkler ≥ 0.93) for members still unmatched.
    # Recovers accent/hyphen/middle-name variants without risking a wrong portrait.
    for key, (pn, name) in members.items():
        if pn in out:
            continue
        best: tuple[float, str, str] | None = None
        for ckey, image, qid in candidates:
            s = jaro_winkler(key, ckey)
            if s >= 0.93 and (best is None or s > best[0]):
                best = (s, image, qid)
        if best:
            out[pn] = record(pn, name, best[1], best[2])

    OUT.write_text(json.dumps(sorted(out.values(), key=lambda r: r["name"]), ensure_ascii=False,
                              indent=2))
    print(f"matched {len(out)}/{len(members)} members → {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
