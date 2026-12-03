"""Fedlex consolidations for the legal references of the register gaps.

`data/fedlex_consolidations.json` is a committed snapshot: for each act (ELI, e.g. `cc/2003/510`) the
consolidated version that was in force on the retrieval date, read from the Fedlex SPARQL endpoint
(https://fedlex.data.admin.ch/sparqlendpoint, JOLUX). A consolidation that is announced but not yet in
force (Fedlex lists future versions) is never taken. `run()` of the measures only reads the snapshot, so
the measures CLI is offline and deterministic. Only

    python -m st_measures.fedlex --refresh [--on YYYY-MM-DD]

talks to the network; it aborts on any failed request and never writes a partial snapshot.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

SNAPSHOT = Path(__file__).resolve().parent / "data" / "fedlex_consolidations.json"
ENDPOINT = "https://fedlex.data.admin.ch/sparqlendpoint"
USER_AGENT = "open-data-research-client/0.1"
JOLUX = "PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>\n"
DEU = "<http://publications.europa.eu/resource/authority/language/DEU>"
FRA = "<http://publications.europa.eu/resource/authority/language/FRA>"
PAGE = "https://www.fedlex.admin.ch/eli/{eli}/de"


def _sparql(query: str) -> list[dict[str, dict[str, str]]]:
    url = ENDPOINT + "?" + urllib.parse.urlencode({"query": query})
    req = urllib.request.Request(url, headers={"Accept": "application/sparql-results+json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)["results"]["bindings"]


def in_force(eli: str, on: str) -> dict[str, Any]:
    """The consolidation of `eli` in force on `on` (ISO date) and the German short title."""
    act = f"<https://fedlex.data.admin.ch/eli/{eli}>"
    rows = _sparql(JOLUX + f"""SELECT ?d ?e WHERE {{ ?c a jolux:Consolidation ; jolux:isMemberOf {act} ;
        jolux:dateApplicability ?d . OPTIONAL {{ ?c jolux:dateEndApplicability ?e }}
        FILTER(?d <= "{on}"^^<http://www.w3.org/2001/XMLSchema#date>) }} ORDER BY DESC(?d) LIMIT 1""")
    if not rows:
        raise RuntimeError(f"Fedlex: no consolidation of {eli} in force on {on}")
    d, e = rows[0]["d"]["value"], rows[0].get("e", {}).get("value")
    if e is not None and e < on:
        raise RuntimeError(f"Fedlex: latest consolidation of {eli} ended {e}, before {on}")
    t = _sparql(JOLUX + f"""SELECT ?t ?s WHERE {{ {act} jolux:isRealizedBy ?x . ?x jolux:language {DEU} ; jolux:title ?t .
        OPTIONAL {{ ?x jolux:titleShort ?s }} }} LIMIT 1""")
    f = _sparql(JOLUX + f"""SELECT ?t ?s WHERE {{ {act} jolux:isRealizedBy ?x . ?x jolux:language {FRA} ; jolux:title ?t .
        OPTIONAL {{ ?x jolux:titleShort ?s }} }} LIMIT 1""")
    return {"consolidation": d, "in_force_until": e, "title": t[0]["t"]["value"] if t else None,
            "short": t[0].get("s", {}).get("value") if t else None,
            "short_fr": f[0].get("s", {}).get("value") if f else None, "url": PAGE.format(eli=eli)}


def load() -> dict[str, Any]:
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def lookup(snapshot: dict[str, Any], eli: str) -> dict[str, Any]:
    try:
        return snapshot["acts"][eli]
    except KeyError:
        raise KeyError(f"{eli} is not in data/fedlex_consolidations.json; run `python -m st_measures.fedlex --refresh`") from None


def elis_in_use() -> list[str]:
    from . import register_gaps as G

    return sorted({x["eli"] for g in G.load_definitions()["gaps"] for x in g["legal_basis"] if x.get("eli")})


def refresh(on: str | None = None) -> dict[str, Any]:
    on = on or date.today().isoformat()
    acts = {}
    for eli in elis_in_use():
        acts[eli] = in_force(eli, on)
        time.sleep(0.4)
    data = {"schema": 1, "source": "Fedlex (SPARQL, https://fedlex.data.admin.ch/sparqlendpoint)",
            "retrieved": on, "acts": acts}
    SNAPSHOT.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--refresh", action="store_true", required=True)
    ap.add_argument("--on", default=None, help="date the consolidation must be in force (default: today)")
    args = ap.parse_args(argv)
    data = refresh(args.on)
    for eli, a in data["acts"].items():
        print(f"{eli}: {a['short']} in force since {a['consolidation']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
