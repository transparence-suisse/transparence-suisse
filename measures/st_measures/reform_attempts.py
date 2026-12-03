"""Earlier parliamentary reform attempts per register gap (strategy lever 2:
gap -> evidence -> reform proposal -> earlier attempts with votes).

Two layers, both in data/reform_attempts.json:

* `config`: hand-curated and reviewable. Per gap the search terms that were run against Curia Vista
  titles, the businesses confirmed as really concerning the gap (with the reason), the hits that were
  rejected (with the reason), and what the search cannot cover.
* `snapshot`: fetched by `python -m st_measures.reform_attempts --refresh` from the Parliament OData
  service (https://ws.parlament.ch/odata.svc, source id `curia_vista`): per confirmed business the type,
  title, submission date, submitting body, status trail, group-level vote aggregates, plus the base-rate
  counts over all comparable businesses. `run()` reads only this file, so every published number is
  traceable to a data file (rule 2) and runs without network access.

Rule 1: no individual member is named, not even as author. The submitting body is classified into
council / committee / parliamentary group / single member (unnamed) and the raw author string is never
stored. Votes are aggregated by parliamentary group; the Voting query selects no member identity.

Raw OData responses are cached under harvest/db/curia_cache/ (gitignored, never committed).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

from . import register_gaps as G
from .envelope import REPO_ROOT, ClaimTested, Measurement

DATA_FILE = Path(__file__).resolve().parent / "data" / "reform_attempts.json"
ODATA = G.ODATA
CURIA_URL = "https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId={id}"
REPRO = "PYTHONPATH=measures python -m st_measures.cli --only reform_attempts"
SOURCES = ["curia_vista", "parliament_odata", "fedlex"]
# Business types that propose a change (as opposed to questions or reports).
TYPES = {5: "Mo.", 6: "Po.", 4: "Pa. Iv.", 3: "Kt. Iv."}
# Status ids that document adoption in the status trail (Curia Vista status list).
ADOPT_STATUS = {"Mo.": {26, 209}, "Po.": {26, 209}, "Pa. Iv.": {1}, "Kt. Iv.": {1}}
_FORBIDDEN = re.compile(r"^\(?[A-ZÄÖÜ][a-zäöüé\-]+ [A-ZÄÖÜ][a-zäöüé\-]+\)?$")


# --------------------------------------------------------------------------- cache and transport

def cache_dir() -> Path:
    """harvest/db/curia_cache; a worktree has no harvest/db, so fall back to the main checkout's."""
    env = os.environ.get("ST_CURIA_CACHE")
    if env:
        return Path(env)
    for root in (REPO_ROOT, *REPO_ROOT.parents):
        db = root / "harvest" / "db"
        if db.is_dir():
            return db / "curia_cache" / "odata"
    return REPO_ROOT / "build" / "cache" / "curia_cache" / "odata"


def odata_query(entity: str, params: dict[str, str]) -> tuple[list[dict[str, Any]], int | None] | None:
    qs = "&".join(f"{k}={urllib.parse.quote(v, safe='$=(),')}" for k, v in sorted(params.items()))
    url = f"{ODATA}/{entity}?$format=json&{qs}"
    path = cache_dir() / (hashlib.sha1(url.encode()).hexdigest() + ".json")
    if path.exists():
        return G._results(json.loads(path.read_text(encoding="utf-8")))
    if os.environ.get("ST_OFFLINE"):
        return None
    try:
        payload = G._http_json(url)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"url": url, **payload}, ensure_ascii=False), encoding="utf-8")
    return G._results(payload)


def _need(entity: str, params: dict[str, str]) -> list[dict[str, Any]]:
    res = odata_query(entity, params)
    if res is None:
        raise RuntimeError(f"OData {entity} unavailable (offline and not cached): {params}")
    return res[0]


def _pages(entity: str, params: dict[str, str], page: int = 1000, limit: int = 40000) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for skip in range(0, limit, page):
        rows = _need(entity, {**params, "$top": str(page), "$skip": str(skip)})
        out += rows
        if len(rows) < page:
            break
    return out


# --------------------------------------------------------------------------- search

def _lit(s: str) -> str:
    return s.replace("'", "''")


def search_titles(terms: list[Any], since: str, until: str, field: str = "Title") -> list[dict[str, Any]]:
    """German rows of change-proposing business types whose `field` (Title, or SubmittedText for the
    submitted wording) contains every word of a term. A term is a string or a list of strings."""
    hits: dict[str, dict[str, Any]] = {}
    for term in terms:
        words = [term] if isinstance(term, str) else term
        contains = " and ".join(f"substringof('{_lit(w)}',{field})" for w in words)
        types = " or ".join(f"BusinessType eq {t}" for t in TYPES)
        rows = _pages("Business", {
            "$filter": (f"Language eq 'DE' and ({types}) and {contains} and "
                        f"SubmissionDate ge datetime'{since}T00:00:00' and SubmissionDate lt datetime'{until}T00:00:00'"),
            "$select": "ID,BusinessShortNumber,BusinessTypeAbbreviation,Title,SubmissionDate",
            "$orderby": "ID"})
        for r in rows:
            h = hits.setdefault(r["BusinessShortNumber"], {
                "n": r["BusinessShortNumber"], "type": r["BusinessTypeAbbreviation"],
                "title": G._clean_title(r["Title"]), "submitted": G.odata_date(r["SubmissionDate"]), "terms": []})
            h["terms"].append(" + ".join(words) + ("" if field == "Title" else f" [{field}]"))
    return sorted(hits.values(), key=lambda h: (h["submitted"] or "", h["n"]))


# --------------------------------------------------------------------------- submitting body

_COMMITTEE = re.compile(r"(?i)\b(kommission|commission|commissione|büro|bureau|ufficio|delegation|delegazione|"
                        r"ausschuss|SPK|GPK|FK|WAK|APK)\b")
_GROUP = re.compile(r"(?i)^(fraktion|groupe|gruppo)\b|\bfraktion\b")


def submitting_body(raw: str | None, council: str | None) -> dict[str, str]:
    """Body that submitted a business. Only a group or committee is named; for a single member the raw
    string is a personal name and is read here but never returned or stored (rule 1)."""
    c = council or "Rat nicht angegeben"
    if not raw:
        return {"class": "nicht angegeben", "council": c}
    if _GROUP.search(raw):
        return {"class": "Fraktion", "name": raw.strip(), "council": c}
    if _COMMITTEE.search(raw):
        return {"class": "Kommission oder Büro", "name": raw.strip(), "council": c}
    return {"class": "Einzelmitglied", "council": c}


# --------------------------------------------------------------------------- fetch a business

SECOND_COUNCIL = 11  # status "Motion an 2. Rat": the first council adopted the motion


def derive_outcome(abbr: str, status: str, trail_ids: set[int]) -> str:
    """Outcome from the status trail only. Curia Vista does not distinguish rejection, write-off and
    withdrawal in the trail, so 'nicht angenommen' / 'keine Folge gegeben' cover all three."""
    adopted = bool(trail_ids & ADOPT_STATUS.get(abbr, set()))
    initiative = abbr in ("Pa. Iv.", "Kt. Iv.")
    if adopted:
        return "Folge gegeben" if initiative else "angenommen"
    if status != "Erledigt":
        return "hängig"
    if initiative:
        return "keine Folge gegeben"
    return "Erstrat angenommen, Zweitrat nicht" if SECOND_COUNCIL in trail_ids else "nicht angenommen"


ADOPTED_OUTCOMES = {"Folge gegeben", "angenommen"}


def fetch_attempt(n: str) -> dict[str, Any]:
    """One business as a flat record. SubmittedBy is read only through submitting_body()."""
    rows = _need("Business", {
        "$filter": f"Language eq 'DE' and BusinessShortNumber eq '{n}'",
        "$select": ("ID,BusinessShortNumber,BusinessTypeAbbreviation,BusinessTypeName,Title,SubmissionDate,"
                    "SubmissionCouncilName,SubmittedBy,BusinessStatusText,BusinessStatusDate")})
    if not rows:
        return {"n": n, "available": False}
    b = sorted(rows, key=lambda x: x["ID"])[0]
    st = _need("BusinessStatus", {
        "$filter": f"Language eq 'DE' and BusinessNumber eq {b['ID']}",
        "$select": "BusinessStatusId,BusinessStatusName,BusinessStatusDate"})
    trail = [{"date": G.odata_date(s.get("BusinessStatusDate")), "id": s["BusinessStatusId"],
              "status": s["BusinessStatusName"]}
             for s in sorted(st, key=lambda s: (G.odata_date(s.get("BusinessStatusDate")) or "", s["BusinessStatusId"]))]
    ty = b["BusinessTypeAbbreviation"].replace(". ", ".").replace("Pa.Iv.", "Pa. Iv.").replace("Kt.Iv.", "Kt. Iv.")
    return {
        "n": b["BusinessShortNumber"], "available": True, "id": b["ID"], "link": CURIA_URL.format(id=b["ID"]),
        "type": ty, "type_name": b["BusinessTypeName"], "title": G._clean_title(b["Title"]),
        "submitted": G.odata_date(b["SubmissionDate"]),
        "submitting_body": submitting_body(b.get("SubmittedBy"), b.get("SubmissionCouncilName")),
        "status": b["BusinessStatusText"], "status_date": G.odata_date(b.get("BusinessStatusDate")),
        "status_trail": trail,
        "documented_adoption": bool({s["id"] for s in trail} & ADOPT_STATUS.get(ty, set())),
        "outcome": derive_outcome(ty, b["BusinessStatusText"], {s["id"] for s in trail}),
        "roll_call_votes": G.fetch_votes(b["ID"], query=odata_query),
    }


# --------------------------------------------------------------------------- base rate

def fetch_population(since: str, until: str) -> dict[str, Any]:
    """All Mo./Po./Pa. Iv./Kt. Iv. submitted in the period, with the documented-adoption rule applied."""
    adopt_ids = sorted({i for s in ADOPT_STATUS.values() for i in s})
    adopted_by_status: dict[int, set[int]] = {i: set() for i in adopt_ids}
    for sid in adopt_ids:
        for r in _pages("BusinessStatus", {"$filter": f"Language eq 'DE' and BusinessStatusId eq {sid}",
                                          "$select": "BusinessNumber", "$orderby": "BusinessNumber"}):
            adopted_by_status[sid].add(r["BusinessNumber"])
    out: dict[str, Any] = {}
    for tid, abbr in TYPES.items():
        rows = _pages("Business", {
            "$filter": (f"Language eq 'DE' and BusinessType eq {tid} and SubmissionDate ge datetime'{since}T00:00:00' "
                        f"and SubmissionDate lt datetime'{until}T00:00:00'"),
            "$select": "ID,BusinessStatusText", "$orderby": "ID"})
        ids = {r["ID"] for r in rows}
        adopted = set().union(*(adopted_by_status[i] for i in ADOPT_STATUS[abbr])) & ids
        decided = {r["ID"] for r in rows if r["BusinessStatusText"] == "Erledigt"}
        out[abbr] = {"submitted": len(ids), "decided": len(decided), "pending": len(ids) - len(decided),
                     "adopted_documented": len(adopted), "adopted_decided": len(adopted & decided)}
    return out


# --------------------------------------------------------------------------- data file

def load_data() -> dict[str, Any]:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def save_data(data: dict[str, Any]) -> None:
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def selected_numbers(config: dict[str, Any]) -> list[str]:
    """Businesses that were confirmed (direct) or kept as related in at least one gap, sorted."""
    return sorted({h["n"] for g in config["gaps"].values() for h in g["hits"] if h["decision"] in ("direct", "related")})


def research(config: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Re-run the stored searches. Returns hits that carry no decision yet, per gap."""
    p = config["period"]
    new: dict[str, list[dict[str, Any]]] = {}
    for slug, g in config["gaps"].items():
        known = {h["n"] for h in g["hits"]}
        found: dict[str, dict[str, Any]] = {}
        for s in g["search"]:
            for h in search_titles(s["terms"], p["since"], p["until"], s["field"]):
                found.setdefault(h["n"], h)
        fresh = [h for n, h in sorted(found.items()) if n not in known]
        if fresh:
            new[slug] = fresh
    return new


# --------------------------------------------------------------------------- derived numbers

def _pct(a: int, b: int) -> float | None:
    return round(100 * a / b, 1) if b else None


def gap_attempts(data: dict[str, Any], slug: str, decision: str = "direct") -> list[dict[str, Any]]:
    """Snapshot record plus the curated match reason and outcome, oldest first."""
    cfg, snap = data["config"], data["snapshot"]["attempts"]
    out = []
    for h in cfg["gaps"][slug]["hits"]:
        if h["decision"] != decision:
            continue
        out.append({**snap[h["n"]], "why": h["why"], "note": cfg["notes"].get(h["n"], "")})
    return sorted(out, key=lambda a: (a["submitted"] or "", a["n"]))


def unique_direct(data: dict[str, Any]) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for slug in data["config"]["gaps"]:
        for a in gap_attempts(data, slug):
            seen.setdefault(a["n"], a)
    return sorted(seen.values(), key=lambda a: (a["submitted"] or "", a["n"]))


def base_rate(data: dict[str, Any]) -> dict[str, Any]:
    """Adopted share of the direct attempts against all comparable businesses of the same types and
    period, both under the same documented-adoption rule (status trail), decided businesses only.
    `expected` re-weights the population rate to the attempts' type mix."""
    pop = data["snapshot"]["population"]
    att = unique_direct(data)
    rows = []
    for t in TYPES.values():
        mine = [a for a in att if a["type"] == t]
        dec = [a for a in mine if a["status"] == "Erledigt"]
        ad = [a for a in dec if a["documented_adoption"]]
        p = pop[t]
        rate = p["adopted_decided"] / p["decided"] if p["decided"] else 0.0
        rows.append({"type": t, "attempts": len(mine), "attempts_decided": len(dec), "attempts_adopted": len(ad),
                     "population_submitted": p["submitted"], "population_decided": p["decided"],
                     "population_adopted": p["adopted_decided"], "population_share_pct": _pct(p["adopted_decided"], p["decided"]),
                     "expected_adopted": round(len(dec) * rate, 2)})
    tot = lambda k: sum(r[k] for r in rows)  # noqa: E731
    out = {
        "by_type": rows,
        "attempts": tot("attempts"), "attempts_decided": tot("attempts_decided"),
        "attempts_adopted": tot("attempts_adopted"),
        "attempts_share_pct": _pct(tot("attempts_adopted"), tot("attempts_decided")),
        "population_submitted": tot("population_submitted"), "population_decided": tot("population_decided"),
        "population_adopted": tot("population_adopted"),
        "population_share_pct": _pct(tot("population_adopted"), tot("population_decided")),
        "expected_adopted": round(sum(r["expected_adopted"] for r in rows), 1),
    }
    cur: Counter[str] = Counter(a["outcome"] for a in att if a["type"] in TYPES.values())
    out["outcomes"] = dict(sorted(cur.items()))
    out["first_council_only"] = cur.get("Erstrat angenommen, Zweitrat nicht", 0)
    return out


def refresh(fetch_search: bool = True) -> dict[str, Any]:
    """Rebuild the snapshot (attempts, votes, base-rate population) from the OData service."""
    data = load_data()
    cfg = data["config"]
    attempts = {n: fetch_attempt(n) for n in selected_numbers(cfg)}
    population = fetch_population(cfg["period"]["since"], cfg["period"]["until"])
    data["snapshot"] = {"retrieved": time.strftime("%Y-%m-%d"), "attempts": attempts, "population": population}
    save_data(data)
    if fetch_search:
        new = research(cfg)
        for slug, hits in new.items():
            print(f"UNDECIDED hits for {slug}: " + ", ".join(f"{h['n']} {h['title'][:50]}" for h in hits))
    return data


# --------------------------------------------------------------------------- measurement

def gap_summary(data: dict[str, Any], slug: str) -> dict[str, Any]:
    direct = gap_attempts(data, slug)
    related = gap_attempts(data, slug, "related")
    hits = data["config"]["gaps"][slug]["hits"]
    return {
        "slug": slug, "search_hits": len(hits),
        "direct": direct, "related": related,
        "rejected": [h for h in hits if h["decision"] == "rejected"],
        "terms": data["config"]["gaps"][slug]["search"],
        "outcomes": dict(sorted(Counter(a["outcome"] for a in direct).items())),
        "adopted": sum(1 for a in direct if a["outcome"] in ADOPTED_OUTCOMES),
        "with_votes": sum(1 for a in direct if a["roll_call_votes"]),
    }


def claim_verdicts(data: dict[str, Any], br: dict[str, Any], gaps: dict[str, dict[str, Any]]) -> list[ClaimTested]:
    c = data["config"]["claims"]
    covered = [s for s, g in gaps.items() if g["direct"]]
    empty = [s for s, g in gaps.items() if not g["direct"]]
    titles = {g["slug"]: g["title"] for g in G.load_definitions()["gaps"]}
    why_never = (f"Für {len(covered)} von {len(gaps)} Lücken gibt es mindestens einen direkten Vorstoss "
                 f"({br['attempts']} verschiedene Geschäfte {data['config']['period']['label']}); "
                 f"ohne direkten Vorstoss blieben {len(empty)} Lücken ({', '.join('«' + titles.get(e, e) + '»' for e in empty) or 'keine'}).")
    ok = bool(br["attempts"]) and not empty
    verdict_never = "not supported" if ok else ("inconclusive" if covered else "supported")
    sh_a, sh_p = br["attempts_share_pct"], br["population_share_pct"]
    why_fail = (f"Von {br['attempts_decided']} erledigten direkten Geschäften erreichten {br['attempts_adopted']} "
                f"die Annahme im Sinn der Regel (Anteil {sh_a} Prozent); bei gleicher Artenmischung wären "
                f"{br['expected_adopted']} zu erwarten, die Vergleichsgesamtheit liegt bei {sh_p} Prozent "
                f"({br['population_adopted']} von {br['population_decided']}). "
                f"Weitere {br['first_council_only']} wurden nur im Erstrat angenommen.")
    verdict_fail = "not supported" if br["attempts_adopted"] else "supported"
    return [ClaimTested(c["never_asked"], c["never_asked_source"], verdict_never, why_never),
            ClaimTested(c["always_fail"], c["always_fail_source"], verdict_fail, why_fail)]


def build_measurements() -> list[Measurement]:
    data = load_data()
    cfg = data["config"]
    gaps = {slug: gap_summary(data, slug) for slug in cfg["gaps"]}
    br = base_rate(data)
    claims = claim_verdicts(data, br, gaps)
    results = {
        "title": "Frühere Reformversuche je Registerlücke",
        "period": cfg["period"], "adoption_rule": cfg["adoption_rule"],
        "retrieved": data["snapshot"]["retrieved"],
        "gaps": gaps, "base_rate_detail": br, "not_covered": cfg["not_covered"],
    }
    m = Measurement(
        name="reform_attempts",
        question=("Wurde das Parlament schon gebeten, die Registerlücken zu schliessen, und wie hat es "
                  "entschieden, im Vergleich zu ähnlichen Vorstössen?"),
        method=("Stichwortsuche in Titel und eingereichtem Wortlaut der Curia-Vista-Geschäfte (Parlament-OData, "
                "deutsche Zeilen) mit gespeicherten Suchbegriffen je Lücke; jeder Treffer von Hand geprüft und als "
                "direkt, verwandt oder verworfen begründet. Ausgang aus dem Statusverlauf, Abstimmungen nach "
                "Fraktion aggregiert, Einreichende nur als Gremium."),
        coverage={"gaps": len(gaps), "businesses_direct": br["attempts"],
                  "businesses_related": len({a["n"] for g in gaps.values() for a in g["related"]}),
                  "search_hits_total": sum(g["search_hits"] for g in gaps.values()),
                  "period": cfg["period"]["label"], "snapshot": data["snapshot"]["retrieved"]},
        results=results,
        base_rate={"reading": claims[1].why, "claim": cfg["claims"]["always_fail"],
                   "rule": cfg["adoption_rule"], "by_type": br["by_type"],
                   "attempts_share_pct": br["attempts_share_pct"], "population_share_pct": br["population_share_pct"],
                   "expected_adopted": br["expected_adopted"]},
        claims_tested=claims,
        caveats=list(cfg["not_covered"]),
        sources=SOURCES, reproducibility=REPRO)
    return [m]


def run() -> list[Measurement]:
    return build_measurements()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--refresh", action="store_true", help="re-fetch snapshot from the OData service")
    args = ap.parse_args(argv)
    if args.refresh:
        refresh()
        print(f"snapshot written to {DATA_FILE}")
    else:
        for m in run():
            print(f"{m.name}: {m.claims_tested[1].why}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
