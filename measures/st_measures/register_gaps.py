"""Register gaps: what the Swiss federal registers do not record, the evidence of the practical
effect, a minimal reform, and the history of parliamentary attempts (strategy lever 2).

One `Measurement` per gap, named `gap_<slug>`. Gap definitions are hand-curated in
data/register_gaps.json; every number is resolved at run time from harvest/public/data/*.json
(prose uses {{evidence_id}} tokens, so numbers cannot drift). Reform history comes from Curia Vista
(Parliament OData service); roll-call votes are aggregated BY PARLIAMENTARY GROUP only, and the
queries never select member identity.

`run()` is offline and deterministic: the reform history is read from data/gap_history.json (a committed
Curia Vista snapshot, businesses shared with reform_attempts.json are copied from it). Only the explicit
`python -m st_measures.register_gaps --refresh` talks to the network, and it aborts on any failed request.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from . import fedlex as FX
from .envelope import REPO_ROOT, ClaimTested, Measurement

# Lines that quote a retracted claim in order to refute it carry the st_rules marker
# (rules/st_rules/retraction.py MARKER), so the retraction guard can tell refutation from reuse.
_QUOTE = " <!-- st-rules: quotes-retraction -->"

GAPS_FILE = Path(__file__).resolve().parent / "data" / "register_gaps.json"
HISTORY_FILE = GAPS_FILE.with_name("gap_history.json")
PUBLIC = REPO_ROOT / "harvest" / "public" / "data"
CACHE = REPO_ROOT / "build" / "cache" / "register_gaps"
README = REPO_ROOT / "docs" / "gaps" / "README.md"
REPRO = "PYTHONPATH=measures python -m st_measures.cli --only register_gaps"

ODATA = "https://ws.parlament.ch/odata.svc"
USER_AGENT = "open-data-research-client/0.1"
THROTTLE_S = 0.4
NO_GROUP = "(ohne Fraktion)"
FINAL_RE = re.compile(r"gesamtabstimmung|schlussabstimmung|votation finale|votazione finale", re.I)
DECISIVE_RE = re.compile(r"eintreten|folge geben|annahme|ablehnung|rückweisung|überweisung|"
                         r"entrer en matière|donner suite|adoption", re.I)
GENERIC_STATUS = {"Erledigt", "Im Rat noch nicht behandelt", "Eingereicht"}
MAX_VOTES = 4
SOURCE_NAMES = {"fedlex": "Fedlex", "lexfind": "lexfind.ch"}


# --------------------------------------------------------------------------- evidence

_TOKEN = re.compile(r"[^.\[\]]+|\[\d+\]")


def resolve_path(obj: Any, path: str) -> Any:
    """Resolve 'a.b[0].c' against parsed JSON."""
    cur = obj
    for tok in _TOKEN.findall(path):
        cur = cur[int(tok[1:-1])] if tok.startswith("[") else cur[tok]
    return cur


def _de_num(s: str) -> str:
    return s.replace(".", ",")


def fmt_value(value: Any, fmt: str) -> str:
    if fmt == "pct_frac":
        return _de_num(f"{value * 100:.1f}") + " %"
    if fmt == "pct":
        return _de_num(f"{value:.1f}") + " %"
    if fmt == "int":
        return f"{int(value):,}".replace(",", "’")
    if fmt == "bool_de":
        return "ja" if value else "nein"
    return str(value)


def load_definitions() -> dict[str, Any]:
    return json.loads(GAPS_FILE.read_text(encoding="utf-8"))


_FILE_CACHE: dict[str, Any] = {}


def _load_public(name: str) -> Any:
    if name not in _FILE_CACHE:
        _FILE_CACHE[name] = json.loads((PUBLIC / name).read_text(encoding="utf-8"))
    return _FILE_CACHE[name]


BUILD_PREFIX = "build/measures/"


def _load_measurement(file: str) -> Any:
    """Evidence from a measurement envelope (file 'build/measures/<name>.json'). The envelope is rebuilt
    in-process from its module (st_measures.intercantonal, st_measures.consultation_periods, st_measures.procurement), so the gap does not depend on build/ being present."""
    name = file.removeprefix(BUILD_PREFIX).removesuffix(".json")
    if name not in _FILE_CACHE:
        if name.startswith("intercantonal_"):
            from . import intercantonal as producer  # lazy, as for reform_attempts
        elif name == "consultation_periods":
            from . import consultation_periods as producer
        elif name.startswith("procurement_"):
            from . import procurement as producer
        else:
            raise KeyError(f"no in-process producer for measurement {name}")
        for m in producer.run():
            _FILE_CACHE[m.name] = {"results": m.results, "base_rate": m.base_rate}
    return _FILE_CACHE[name]


_LEAD_SNAPSHOT: dict[str, Any] = {}


def _lead_snapshot() -> dict[str, Any]:
    if not _LEAD_SNAPSHOT:
        from . import lead_extracts
        _LEAD_SNAPSHOT.update(lead_extracts.load())
    return _LEAD_SNAPSHOT


def _is_lead(file: str) -> bool:
    return file in _lead_snapshot()["files"]


LEAD_SNAPSHOT_SOURCE = "measures/st_measures/data/lead_extracts.json"


def evidence_path(e: dict[str, Any]) -> str:
    """Where the value sits in the cited source file. For a lead file that is the snapshot entry."""
    if _is_lead(e["file"]):
        from . import lead_extracts
        return f'files["{e["file"]}"].values["{lead_extracts.key(e["path"], e.get("agg"))}"]'
    return e["path"]


def evidence_source(file: str) -> str:
    if file.startswith(BUILD_PREFIX):
        return file
    if _is_lead(file):  # lead files stay local; the cited scalar comes from the committed snapshot
        return LEAD_SNAPSHOT_SOURCE
    return f"harvest/public/data/{file}"


def _aggregate(value: Any, agg: str | None) -> Any:
    """Derived evidence values: `len` counts the items of a list, `sum_len_groups` adds up the `groups` lists of
    the entries (a host with several groups counts each group)."""
    if agg is None:
        return value
    if agg == "len":
        return len(value)
    if agg == "sum_len_groups":
        return sum(len(x["groups"]) for x in value)
    raise KeyError(f"unknown evidence aggregation {agg!r}")


def resolve_evidence(gap: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    values: dict[str, Any] = {}
    for e in gap["evidence"]:
        if _is_lead(e["file"]):
            from . import lead_extracts
            value = lead_extracts.lookup(_lead_snapshot(), e["file"], e["path"], e.get("agg"))
        else:
            data = _load_measurement(e["file"]) if e["file"].startswith(BUILD_PREFIX) else _load_public(e["file"])
            value = _aggregate(resolve_path(data, e["path"]), e.get("agg"))
        if e.get("per"):  # a share: this value over another evidence value of the same gap
            value = value / values[e["per"]]
        values[e["id"]] = value
        out.append({
            "id": e["id"], "label": e["label"], "role": e["role"], "value": value,
            "display": fmt_value(value, e["fmt"]),
            "source": evidence_source(e["file"]), "path": evidence_path(e),
        })
    return out


def fr_ref(ref: str, act: dict[str, Any]) -> str:
    """French form of a statute citation: the act's French abbreviation (from Fedlex) and the usual French
    markers (art., al., let., annexe, RS)."""
    out = ref
    if act.get("short") and act.get("short_fr") and out.startswith(act["short"]):
        out = act["short_fr"] + out[len(act["short"]):]
    for de, fr in (("Art.", "art."), ("Abs.", "al."), ("Bst.", "let."), ("Anhang", "annexe"), (" und ", " et "),
                   ("(SR ", "(RS ")):
        out = out.replace(de, fr)
    return out


def resolve_legal(x: dict[str, Any], snapshot: dict[str, Any]) -> dict[str, Any]:
    """A legal reference with the consolidation in force on the Fedlex retrieval date (data/fedlex_consolidations.json).
    References without an ELI carry their own source ('lexfind') or none."""
    out = dict(x)
    out.setdefault("source", None)
    out.setdefault("url", None)
    out["retrieved"] = None
    if x.get("eli"):
        act = FX.lookup(snapshot, x["eli"])
        out.update(source="fedlex", url=act["url"], consolidation=act["consolidation"], retrieved=snapshot["retrieved"])
        out.setdefault("ref_fr", fr_ref(x["ref"], act))
    else:
        out.setdefault("consolidation", None)
    return out


def render(text: str, evidence: list[dict[str, Any]]) -> str:
    disp = {e["id"]: e["display"] for e in evidence}

    def sub(m: re.Match[str]) -> str:
        return disp[m.group(1)]  # KeyError on an unknown token is intended

    return re.sub(r"\{\{(\w+)\}\}", sub, text)


# --------------------------------------------------------------------------- OData

def _cache_path(key: str) -> Path:
    return CACHE / "odata" / (hashlib.sha1(key.encode()).hexdigest() + ".json")


_last_request = [0.0]


def _http_json(url: str) -> Any:
    wait = THROTTLE_S - (time.monotonic() - _last_request[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.load(r)
    _last_request[0] = time.monotonic()
    return data


def _results(payload: Any) -> tuple[list[dict[str, Any]], int | None]:
    d = payload["d"]
    if isinstance(d, list):
        return d, None
    count = d.get("__count")
    return d["results"], int(count) if count is not None else None


def odata_query(entity: str, params: dict[str, str]) -> tuple[list[dict[str, Any]], int | None] | None:
    """Cached, throttled OData GET. None when offline/unavailable and not cached."""
    qs = "&".join(f"{k}={urllib.parse.quote(v, safe='$=(),')}" for k, v in sorted(params.items()))
    url = f"{ODATA}/{entity}?$format=json&{qs}"
    path = _cache_path(url)
    if path.exists():
        return _results(json.loads(path.read_text(encoding="utf-8")))
    if os.environ.get("ST_OFFLINE"):
        return None
    try:
        payload = _http_json(url)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"url": url, **payload}, ensure_ascii=False), encoding="utf-8")
    return _results(payload)


def odata_date(value: str | None) -> str | None:
    if not value:
        return None
    m = re.search(r"-?\d+", value)
    if not m:
        return None
    return time.strftime("%Y-%m-%d", time.gmtime(int(m.group()) / 1000))


def aggregate_votings(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Counts per parliamentary group. Reads only group and decision fields, by construction."""
    groups: dict[str, dict[str, int]] = defaultdict(lambda: {"yes": 0, "no": 0, "abstain": 0, "not_voting": 0})
    for r in rows:
        text = (r.get("DecisionText") or "").strip().lower()
        key = {"ja": "yes", "nein": "no", "enthaltung": "abstain"}.get(text, "not_voting")
        groups[r.get("ParlGroupName") or NO_GROUP][key] += 1
    return {g: dict(groups[g]) for g in sorted(groups)}


def _clean_title(title: str) -> str:
    """Drop a trailing '(Lastname Firstname)' author tag that some older titles carry."""
    m = re.search(r"\s*\(([A-ZÄÖÜ][^()\d]{2,40})\)$", title)
    if m and len(m.group(1).split()) <= 3 and all(w[:1].isupper() for w in m.group(1).split()):
        return title[:m.start()]
    return title


_NAME_AFTER = re.compile(
    r"(?<=Minderheit)(?:\s+(?:[A-ZÄÖÜÉ][\w\-\u2019']*,?|und|et|e))+|"
    r"(?<=minorité)(?:\s+(?:[A-ZÄÖÜÉ][\w\-\u2019']*,?|und|et|e))+|"
    r"(?<=minoranza)(?:\s+(?:[A-ZÄÖÜÉ][\w\-\u2019']*,?|und|et|e))+|"
    r"(?<=Einzelanträge)(?:\s+(?:[A-ZÄÖÜÉ][\w\-\u2019']*,?|und|et|e))+|"
    r"(?<=individuelles)(?:\s+(?:[A-ZÄÖÜÉ][\w\-\u2019']*,?|und|et|e))+|"
    r"(?<=individuali)(?:\s+(?:[A-ZÄÖÜÉ][\w\-\u2019']*,?|und|et|e))+|"
    r"(?<=\bAntrag)(?:\s+(?:[A-ZÄÖÜÉ][\w\-\u2019']*,?|und))+")


def anon_text(text: str | None) -> str | None:
    """Remove member names that vote meaning texts attach to proposals ('Minderheit Muster')."""
    return _NAME_AFTER.sub("", text) if text else text


def fetch_votes(business_id: int, query: Any = None) -> list[dict[str, Any]]:
    """Group-level vote aggregates for a business. `query` replaces odata_query (e.g. another cache)."""
    query = query or odata_query
    res = query("Vote", {
        "$filter": f"Language eq 'DE' and BusinessNumber eq {business_id}",
        "$select": "ID,Subject,MeaningYes,MeaningNo,VoteEnd,SessionName", "$top": "400"})
    if res is None:
        return []
    votes = sorted(res[0], key=lambda v: (odata_date(v.get("VoteEnd")) or "", v["ID"]))
    final = [v for v in votes if FINAL_RE.search(v.get("Subject") or "")]
    decisive = [v for v in votes if DECISIVE_RE.search(v.get("Subject") or "")]
    chosen, selection = ((final, "final_vote") if final else (decisive, "decisive_vote") if decisive
                         else (votes[-3:], "last_votes"))
    out = []
    for v in chosen[:MAX_VOTES]:
        agg = query("Voting", {
            "$filter": f"IdVote eq {v['ID']} and Language eq 'DE'",
            "$select": "ParlGroupName,Decision,DecisionText", "$top": "400", "$inlinecount": "allpages"})
        if agg is None:
            continue
        rows, count = agg
        by_group = aggregate_votings(rows)
        totals = {k: sum(g[k] for g in by_group.values()) for k in ("yes", "no", "abstain", "not_voting")}
        out.append({
            "vote_id": v["ID"], "date": odata_date(v.get("VoteEnd")), "session": v.get("SessionName"),
            "subject": anon_text(v.get("Subject")) or "(ohne Titel)",
            "meaning_yes": anon_text(v.get("MeaningYes")), "meaning_no": anon_text(v.get("MeaningNo")),
            "selection": selection,
            "chamber_inferred": "Nationalrat" if (count or len(rows)) > 100 else "Ständerat",
            "totals": totals, "by_group": by_group,
        })
    return out


def gap_outcome(abbr: str, status: str, trail_ids: set[int]) -> str:
    """Outcome from the status trail, the same rule as reform_attempts.derive_outcome, so a gap page and the
    reform-attempts measure agree. Business types that do not propose a change (interpellations, questions,
    messages) have no adoption status; they are only 'hängig' or 'erledigt'."""
    from . import reform_attempts as RA  # lazy: reform_attempts imports this module

    if abbr in RA.ADOPT_STATUS:
        return RA.derive_outcome(abbr, status, trail_ids)
    return "hängig" if status != "Erledigt" else "erledigt"


def history_entry(a: dict[str, Any]) -> dict[str, Any]:
    """One snapshot business (reform_attempts.fetch_attempt record) in the shape of a gap's reform history."""
    if not a.get("available"):
        return {"short_number": a["n"], "available": False}
    ids = {t["id"] for t in a["status_trail"]}
    return {
        "short_number": a["n"], "available": True, "title": a["title"], "type": a["type_name"],
        "type_abbreviation": a["type"], "submitted": a["submitted"], "link": a["link"],
        "status": a["status"], "status_date": a["status_date"],
        "status_trail": [{"date": t["date"], "status": t["status"]} for t in a["status_trail"]],
        "outcome": gap_outcome(a["type"], a["status"], ids), "roll_call_votes": a["roll_call_votes"]}


def load_history() -> dict[str, Any]:
    return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))


def refresh_history() -> dict[str, Any]:
    """Rebuild data/gap_history.json from Curia Vista (explicit, networked). Businesses already in the
    reform-attempts snapshot are copied from it so the two measures cannot disagree; the others are fetched
    with the same function. Any failed request aborts: a half snapshot must never be written."""
    from . import reform_attempts as RA

    def strict(entity: str, params: dict[str, str]) -> Any:
        res = RA.odata_query(entity, params)
        if res is None:
            raise RuntimeError(f"OData {entity} unavailable: {params}")
        return res

    ra = RA.load_data().get("snapshot", {}).get("attempts", {})
    nums = sorted({h["n"] for g in load_definitions()["gaps"] for h in g["history_businesses"]})
    out = {}
    for n in nums:
        a = ra.get(n)
        if a is None:
            a = RA.fetch_attempt(n)
            if a["available"]:
                a["roll_call_votes"] = fetch_votes(a["id"], query=strict)
        if not a.get("available"):
            raise RuntimeError(f"business {n} not found in Curia Vista")
        out[n] = history_entry(a)
    data = {"schema": 1, "source": "Curia Vista (Parlament-OData, https://ws.parlament.ch/odata.svc)",
            "retrieved": time.strftime("%Y-%m-%d"), "businesses": out}
    HISTORY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return data


def build_history(gap: dict[str, Any], snapshot: dict[str, Any]) -> dict[str, Any]:
    entries = []
    for item in gap["history_businesses"]:
        key = item["n"]
        if key not in snapshot["businesses"]:
            raise KeyError(f"{key} is not in data/gap_history.json; run `python -m st_measures.register_gaps --refresh`")
        entries.append({**snapshot["businesses"][key], "relevance": item["relevance"]})
    entries.sort(key=lambda e: (e.get("submitted") or "9999", e["short_number"]))
    found = [e for e in entries if e["available"]]
    return {
        "curated": len(entries), "retrieved": len(found),
        "by_type": dict(sorted(Counter(e["type"] for e in found).items())),
        "by_outcome": dict(sorted(Counter(e["outcome"] for e in found).items())),
        "by_relevance": dict(sorted(Counter(e["relevance"] for e in entries).items())),
        "with_roll_call_votes": sum(1 for e in found if e["roll_call_votes"]),
        "businesses": entries,
    }


# --------------------------------------------------------------------------- measurements

def build_measurements() -> list[Measurement]:
    defs = load_definitions()
    snapshot = load_history()
    fedlex_snapshot = FX.load()
    ms = []
    for gap in defs["gaps"]:
        ev = resolve_evidence(gap)
        by_id = {e["id"]: e for e in ev}
        history = build_history(gap, snapshot)
        rates = [{"id": i, "label": by_id[i]["label"], "display": by_id[i]["display"],
                  "value": by_id[i]["value"], "source": by_id[i]["source"], "path": by_id[i]["path"]}
                 for i in gap["base_rate_ids"]]
        base_rate = {"rates": rates, "reading": render(gap["base_rate_reading"], ev)}
        if gap.get("base_rate_note"):
            base_rate["note"] = gap["base_rate_note"]
        refuted = [e for e in ev if e["role"] == "refuted_claim"]
        if refuted:
            base_rate["claims_refuted"] = [{"id": e["id"], "text": e["value"]} for e in refuted]
        legal = [resolve_legal(x, fedlex_snapshot) for x in gap["legal_basis"]]
        claims = [ClaimTested(defs["generic_claim"]["claim"], defs["generic_claim"]["source"],
                              gap["claim"]["verdict"], render(gap["claim"]["why"], ev))]
        for x in gap.get("extra_claims", []):
            claims.append(ClaimTested(by_id[x["claim_ref"]]["value"], x["source"], x["verdict"],
                                      render(x["why"], ev)))
        results = {
            "title": gap["title"],
            "what_is_not_recorded": render(gap["what_is_not_recorded"], ev),
            "legal_basis": legal,
            "evidence": ev,
            "reform": {**gap["reform"], "status_of_comparisons": "context, not claims about effect"},
            "reform_history": history,
        }
        ms.append(Measurement(
            name=f"gap_{gap['slug']}", question=gap["question"],
            method=("Gap definition curated by hand from the statute text read on Fedlex; evidence numbers resolved "
                    "from published data files by file and key path; reform history from Curia Vista (Parliament "
                    "OData, German rows), roll-call votes aggregated by parliamentary group only."),
            coverage={"evidence_files": sorted({e["source"] for e in ev}),
                      "legal_references": [{"ref": x["ref"], "verified": x["verified"], "source": x["source"],
                                            "consolidation": x["consolidation"], "retrieved": x["retrieved"]}
                                           for x in legal],
                      "odata_businesses_curated": history["curated"],
                      "odata_businesses_retrieved": history["retrieved"]},
            results=results, base_rate=base_rate, claims_tested=claims,
            caveats=[*(render(c, ev) for c in gap["caveats"]),
                     "Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.",
                     "Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren "
                     "Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und "
                     "Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch "
                     "abgestimmt wurde.",
                     "Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den "
                     "Antrag der Mehrheit oder den der Minderheit meinen kann."],
            sources=gap["sources"],
            reproducibility=REPRO))
    return ms


# --------------------------------------------------------------------------- README

def _votes_md(entry: dict[str, Any]) -> list[str]:
    lines = []
    for v in entry["roll_call_votes"]:
        t = v["totals"]
        lines.append(f"  - {v['date']} ({v['chamber_inferred']}, {v['session']}): {v['subject']}. "
                     f"Ja = {v['meaning_yes'] or 'k. A.'}; Nein = {v['meaning_no'] or 'k. A.'}. "
                     f"Total Ja {t['yes']}, Nein {t['no']}, Enthaltung {t['abstain']}, nicht abgestimmt {t['not_voting']}.")
        lines.append("    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |")
        lines.append("    |---|---|---|---|---|")
        for g, c in v["by_group"].items():
            lines.append(f"    | {g} | {c['yes']} | {c['no']} | {c['abstain']} | {c['not_voting']} |")
    return lines


# --------------------------------------------------------------------------- WP14: earlier attempts

def _attempts_data() -> Any:
    """Reform-attempt data (data/reform_attempts.json) as (data, per-gap summaries, base rate), or None."""
    from . import reform_attempts as RA  # lazy: reform_attempts imports this module

    if not RA.DATA_FILE.exists():
        return None
    data = RA.load_data()
    if "snapshot" not in data:
        return None
    gaps = {slug: RA.gap_summary(data, slug) for slug in data["config"]["gaps"]}
    return data, gaps, RA.base_rate(data)


def _direct_count(ra: Any, name: str) -> str:
    if not ra:
        return "keine Daten"
    g = ra[1].get(name.removeprefix("gap_"))
    return str(len(g["direct"])) if g else "noch nicht gesucht"


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ")


def _attempt_votes_md(a: dict[str, Any]) -> list[str]:
    lines = []
    for v in a["roll_call_votes"]:
        t = v["totals"]
        groups = "; ".join(f"{g} {c['yes']}/{c['no']}/{c['abstain']}" for g, c in v["by_group"].items())
        lines.append(f"  - {v['date']} {v['chamber_inferred']}, {v['subject']}: Ja {t['yes']}, Nein {t['no']}, "
                     f"Enthaltung {t['abstain']}, nicht abgestimmt {t['not_voting']}. "
                     f"Fraktionen (Ja/Nein/Enthaltung): {groups}.")
    return lines


def _body(a: dict[str, Any]) -> str:
    b = a["submitting_body"]
    name = f"{b['name']} " if b.get("name") else ""
    return f"{b['class']} {name}({b['council']})".replace("  ", " ")


def _attempts_overview_md(ra: Any) -> list[str]:
    if not ra:
        return []
    data, gaps, br = ra
    cfg = data["config"]
    out = ["", "## Frühere Reformversuche und Basisrate (WP14)", "",
           f"Quelle: Curia Vista (Parlament-OData), Stand {data['snapshot']['retrieved']}, {cfg['period']['label']}. "
           f"Je Lücke wurde mit gespeicherten Suchbegriffen gesucht (`data/reform_attempts.json`) und jeder Treffer von "
           f"Hand als direkt, verwandt oder verworfen begründet. Einreichende erscheinen nur als Gremium; Einzelpersonen "
           f"werden nicht genannt, Abstimmungen nur als Summen und nach Fraktion.", "",
           f"**Getestete Aussage 1.** «{cfg['claims']['never_asked']}»", ""]
    from . import reform_attempts as RA

    never, fail = RA.claim_verdicts(data, br, gaps)
    covered = [s for s, g in gaps.items() if g["direct"]]
    empty = [s for s, g in gaps.items() if not g["direct"]]
    out.append(f"Befund: {len(covered)} von {len(gaps)} Lücken haben mindestens einen direkten früheren Vorstoss, "
               f"{len(empty)} keinen ({', '.join(empty) or 'keine'}). Urteil über die Aussage: **{never.verdict}**.")
    out += ["", f"**Getestete Aussage 2.** «{cfg['claims']['always_fail']}» Urteil: **{fail.verdict}**. {fail.why}", "",
            f"**Basisrate.** {cfg['adoption_rule']}", "",
            "| Art | direkte Vorstösse | davon erledigt | davon angenommen | alle Vorstösse der Art | davon erledigt | davon angenommen | Anteil angenommen (Gesamtheit) | erwartet bei gleicher Artenmischung |",
            "|---|---|---|---|---|---|---|---|---|"]
    for r in br["by_type"]:
        out.append(f"| {r['type']} | {r['attempts']} | {r['attempts_decided']} | {r['attempts_adopted']} | "
                   f"{r['population_submitted']} | {r['population_decided']} | {r['population_adopted']} | "
                   f"{r['population_share_pct']} % | {r['expected_adopted']} |")
    out.append(f"| alle | {br['attempts']} | {br['attempts_decided']} | {br['attempts_adopted']} | "
               f"{br['population_submitted']} | {br['population_decided']} | {br['population_adopted']} | "
               f"{br['population_share_pct']} % | {br['expected_adopted']} |")
    out += ["", f"Direkte Vorstösse: {br['attempts_adopted']} von {br['attempts_decided']} erledigten angenommen "
            f"({br['attempts_share_pct']} %), Vergleichsgesamtheit {br['population_adopted']} von "
            f"{br['population_decided']} ({br['population_share_pct']} %); bei der Artenmischung der direkten Vorstösse "
            f"wären {br['expected_adopted']} angenommene zu erwarten. Nur im Erstrat angenommen: {br['first_council_only']}. "
            f"Ausgang aller direkten Vorstösse: " + ", ".join(f"{k} {v}" for k, v in br["outcomes"].items()) + ".",
            "", "**Was die Suche nicht abdeckt.**", ""]
    out += [f"- {c}" for c in cfg["not_covered"]]
    return out


def _attempts_gap_md(ra: Any, slug: str) -> list[str]:
    if not ra:
        return []
    if slug not in ra[1]:
        return ["", "**Frühere Reformversuche (WP14).** Für diese Lücke wurde noch nicht in Curia Vista gesucht; "
                "es liegt weder eine Suche noch ein Befund vor, das Fehlen von Vorstössen ist damit nicht belegt."]
    data, gaps, _ = ra
    g = gaps[slug]
    rej = len(g["rejected"])
    out = ["", "**Frühere Reformversuche (WP14).** "
           f"{len(g['direct'])} direkte Geschäfte; {len(g['related'])} verwandte (nicht gezählt); {rej} Treffer verworfen "
           f"(von {g['search_hits']} geprüften). "
           + (("Ausgang der direkten: " + ", ".join(f"{k} {v}" for k, v in g["outcomes"].items()) + "; "
               f"{g['with_votes']} mit elektronischer Abstimmung.") if g["direct"] else
              "Kein direkter früherer Vorstoss gefunden; die Suche kann Vorstösse mit anderen Stichwörtern nicht ausschliessen."),
           ""]
    if g["direct"]:
        out += ["| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |",
                "|---|---|---|---|---|---|---|---|"]
        for a in g["direct"]:
            out.append(f"| [{a['n']}]({a['link']}) | {a['type']} | {_cell(a['title'])} | {a['submitted']} | {_body(a)} | "
                       f"{a['outcome']} | {len(a['roll_call_votes'])} | {_cell(a['why'])} |")
        out.append("")
        for a in g["direct"]:
            if a["note"] or a["roll_call_votes"]:
                out.append(f"- {a['n']}:" + (f" {a['note']}" if a["note"] else ""))
                out += _attempt_votes_md(a)
    if g["related"]:
        out += ["", "Verwandt, nicht gezählt:", ""]
        for a in g["related"]:
            out.append(f"- [{a['n']}]({a['link']}) ({a['type']}, {a['submitted']}, {a['outcome']}): {a['title']}. {a['why']}")
    out += ["", "Suchbegriffe (Titel / eingereichter Wortlaut): " + "; ".join(
        f"{'Titel' if s['field'] == 'Title' else 'Wortlaut'}: " + ", ".join(
            t if isinstance(t, str) else "+".join(t) for t in s["terms"]) for s in g["terms"]) + "."]
    return out


def render_readme(ms: list[Measurement]) -> str:
    out = [
        "# Registerlücken", "",
        "Dieses Dokument wird von `st_measures.register_gaps` erzeugt (`" + REPRO + "`). Nicht von Hand ändern: "
        "Zahlen stammen aus den veröffentlichten Datendateien, die Reformgeschichte aus Curia Vista.", "",
        "Jede Lücke ist eine Aussage über ein Register, nicht über "
        "Personen. Basisraten stehen neben der Lücke, die sie sichtbar macht (Regel 5). Vergleiche mit dem Ausland "
        "sind Kontext, keine Aussagen über Wirkung.", "",
        "| Lücke | Belegte Zahl | Reformversuche (Geschäfte) | Direkte frühere Vorstösse (WP14) |",
        "|---|---|---|---|"]
    ra = _attempts_data()
    for m in ms:
        r = m.results
        base_ids = {x["id"] for x in m.base_rate["rates"]}
        keys = [e for e in r["evidence"] if e["id"] in base_ids][:2] or [
            e for e in r["evidence"] if e["role"] == "effect"][:1]
        shown = "; ".join(f"{k['label']}: {k['display']}" for k in keys) or "keine Zahl, strukturelle Lücke"
        h = r["reform_history"]
        direct = _direct_count(ra, m.name)
        out.append(f"| [{r['title']}](#{m.name}) | {shown} | {h['retrieved']} von {h['curated']} | {direct} |")
    # legal references needing attention
    unverified = [(m.results["title"], x) for m in ms for x in m.results["legal_basis"] if not x["verified"]]
    out += ["", "## Nicht verifizierte Rechtsverweise", ""]
    for title, x in unverified:
        out.append(f"- **{x['ref']}** ({title}): {x['note']}")
    allb: dict[str, dict[str, Any]] = {}
    for m in ms:
        for b in m.results["reform_history"]["businesses"]:
            if b["available"]:
                allb[b["short_number"]] = b
    out += _attempts_overview_md(ra)
    out += ["", "## Reformgeschichte insgesamt", "",
            f"{len(allb)} verschiedene Geschäfte (Curia Vista), nach Art und Ausgang:", "",
            "| Art | Anzahl |", "|---|---|"]
    for k, n in sorted(Counter(b["type"] for b in allb.values()).items()):
        out.append(f"| {k} | {n} |")
    out += ["", "| Ausgang (aus dem Statusverlauf) | Anzahl |", "|---|---|"]
    for k, n in sorted(Counter(b["outcome"] for b in allb.values()).items()):
        out.append(f"| {k} | {n} |")
    for m in ms:
        r = m.results
        out += ["", f"## {r['title']}", "", f"<a id=\"{m.name}\"></a>", "", f"**Frage.** {m.question}", "",
                "**Was nicht erfasst ist.** " + r["what_is_not_recorded"], "", "**Rechtsgrundlage.**", ""]
        for x in r["legal_basis"]:
            tag = ((("geprüft auf Fedlex" if x["source"] == "fedlex" else f"gelesen auf {SOURCE_NAMES.get(x['source'], 'anderer Quelle')}")
                    + (f" (Fassung vom {x['consolidation']}, abgerufen {x['retrieved']})" if x["retrieved"]
                       else f" (Fassung vom {x['consolidation']})" if x["consolidation"] else ""))
                   if x["verified"] else "NICHT VERIFIZIERT")
            out.append(f"- {x['ref']}: {x['says']} [{tag}] {x['note']}")
        out += ["", "**Belege** (Datei, Pfad):", ""]
        for e in r["evidence"]:
            val = e["display"] if len(e["display"]) <= 200 else e["display"][:197] + "..."
            mark = _QUOTE if e["role"] == "refuted_claim" else ""
            out.append(f"- {e['label']}: {val} (`{e['source'].split('/')[-1]}`, `{e['path']}`; {e['role']}){mark}")
        out += ["", "**Basisrate.** " + m.base_rate["reading"]]
        for c in m.base_rate.get("claims_refuted", []):
            out.append(f"- Widerlegte Aussage: {c['text']}{_QUOTE}")
        rf = r["reform"]
        out += ["", "**Reformvorschlag.** " + rf["proposal"], "", f"Schliesst: {rf['closes']}", "",
                "Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):", ""]
        for c in rf["comparative"]:
            out.append(f"- {c['jurisdiction']}: {c['what']}")
        h = r["reform_history"]
        out += ["", "**Reformgeschichte (Curia Vista).** "
                f"{h['retrieved']} von {h['curated']} kuratierten Geschäften abgerufen; "
                f"nach Art: {', '.join(f'{k} {v}' for k, v in h['by_type'].items()) or 'keine'}; "
                f"nach Ausgang: {', '.join(f'{k} {v}' for k, v in h['by_outcome'].items()) or 'keine'}.", ""]
        for b in h["businesses"]:
            if not b["available"]:
                out.append(f"- {b['short_number']}: nicht abrufbar")
                continue
            out.append(f"- {b['short_number']} ({b['type_abbreviation']}, {b['submitted']}, {b['relevance']}): "
                       f"{b['title']}. Status: {b['status']}; Ausgang: {b['outcome']}.")
            out += _votes_md(b)
        out += _attempts_gap_md(ra, m.name.removeprefix("gap_"))
        out += ["", "**Getestete Aussage.**", ""]
        for c in m.claims_tested:
            mark = _QUOTE if c.source.startswith("retraction ledger") else ""
            out.append(f"- «{c.claim}» ({c.source}): **{c.verdict}**. {c.why}{mark}")
        out += ["", "**Vorbehalte.**", ""] + [f"- {c}" for c in m.caveats]
    return "\n".join(out) + "\n"


def run(write_readme: bool = True) -> list[Measurement]:
    ms = build_measurements()
    if write_readme:
        README.parent.mkdir(parents=True, exist_ok=True)
        README.write_text(render_readme(ms), encoding="utf-8")
    return ms


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Register gaps; --refresh re-fetches the Curia Vista history snapshot.")
    ap.add_argument("--refresh", action="store_true", help="fetch data/gap_history.json from the OData service")
    args = ap.parse_args(argv)
    if args.refresh:
        data = refresh_history()
        print(f"{len(data['businesses'])} businesses written to {HISTORY_FILE}")
    else:
        for m in run():
            print(m.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
