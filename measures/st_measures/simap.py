"""Cantonal and municipal direct awards, read against the federal base rate.

Input: harvest/public/data/simap_awards.json (award and direct-award notices of cantons, municipalities
and carriers of cantonal or communal tasks on simap.ch, platform relaunch 2024-07-01 onwards) and, as the
base rate, the federal contract list read by ``procurement.direct_awards`` (procurement.json).
One measurement:

  simap_direct_awards   direct-award share by count and value per canton level, against the federal
                        pooled share; and the share of direct awards that state a legal ground.

Only authorities (cantons, municipalities, offices) are named. Suppliers are not named at all here; the
file names only suppliers identifiable as legal persons.
"""

from __future__ import annotations

import gzip
import json
import math
import random
from collections import defaultdict
from typing import Any

from . import procurement as P
from .envelope import REPO_ROOT, ClaimTested, Measurement

DATA = REPO_ROOT / "harvest" / "public" / "data" / "simap_awards.json.gz"
ARCHIVE = REPO_ROOT / "harvest" / "public" / "data" / "simap_awards_archive.json.gz"
REPRO = "PYTHONPATH=adapters:measures python -m st_measures.cli --only simap"
# IVöB 2019 in force per canton, only where a dated source was read. The Gemeindeverband article of 2022-04-19
# lists Aargau and Appenzell Innerrhoden as in force from 2021-07-01 and Thurgau from 2022-04-01; the other
# cantons are not dated here (no complete per-canton table was read), so no canton outside this table is tested.
IVOEB_2019 = {"AG": "2021-07-01", "TG": "2022-04-01"}
IVOEB_SOURCE = "https://www.schweizer-gemeinde.ch/artikel/die-beitritte-zur-ivoeb-2019-kommen-zuegig-voran"
BOOT = 2000
SOURCES = ["simap", "bkb_procurement"]
MIN_CANTON = 50  # cantons below this many notices are listed but have no share quantile
LEVELS = ("cantonal", "other_cantonal", "communal", "other_communal")
# Zürcher Finanzkontrolle, Tätigkeitsbericht 2023: in individual audits (Steueramt IT) contract values were
# set just below the direct-award threshold and the final billing exceeded it.
CLAIM_URL = ("https://www.zh.ch/content/dam/zhweb/bilder-dokumente/organisation/kantonsrat/finanzkontrolle/"
             "taetigkeitsberichte/taetigkeitsbericht_2023.pdf")


def load() -> list[dict[str, Any]]:
    return read_doc()["awards"]


def read_doc() -> dict[str, Any]:
    return json.loads(gzip.decompress(DATA.read_bytes()).decode("utf-8"))


def read_archive() -> dict[str, Any] | None:
    if not ARCHIVE.exists():
        return None
    return json.loads(gzip.decompress(ARCHIVE.read_bytes()).decode("utf-8"))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def newcombe_diff(k1: int, n1: int, k2: int, n2: int) -> dict[str, float] | None:
    """Difference p2 - p1 with Newcombe's hybrid-score 95% interval (method 10)."""
    a, b = wilson(k1, n1), wilson(k2, n2)
    if a is None or b is None:
        return None
    p1, p2 = k1 / n1, k2 / n2
    lo = (p2 - p1) - math.sqrt((p2 - b[0]) ** 2 + (a[1] - p1) ** 2)
    hi = (p2 - p1) + math.sqrt((b[1] - p2) ** 2 + (p1 - a[0]) ** 2)
    return {"diff": round(p2 - p1, 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4)}


def _row(rs: list[dict[str, Any]]) -> dict[str, Any]:
    d = [r for r in rs if r["procedure"] == "direct"]
    valued = [r for r in rs if r["value_chf"] is not None]
    dv = [r for r in valued if r["procedure"] == "direct"]
    tot, dtot = sum(r["value_chf"] for r in valued), sum(r["value_chf"] for r in dv)
    stated = [r for r in d if r["ground_stated"]]
    return {
        "notices": len(rs), "direct": len(d),
        "share_count": round(len(d) / len(rs), 4) if rs else None,
        "notices_with_value": len(valued), "total_chf": tot, "direct_chf": dtot,
        "share_value": round(dtot / tot, 4) if tot else None,
        "direct_with_legal_ground": len(stated),
        "direct_without_any_justification": sum(1 for r in d if r.get("justification_stated") is False),
        "share_ground_stated": round(len(stated) / len(d), 4) if d else None,
    }


def federal_base() -> dict[str, Any]:
    pooled = P.direct_awards(P.load()).results["federal_pooled"]
    return {"contracts": pooled["contracts"], "direct_awards": pooled["direct_awards"],
            "share_count": pooled["share_count"], "share_value": pooled["share_value"],
            "source_file": "federal contract list (central federal administration, contracts from CHF 50\u2019000, 2021-2023)"}


def direct_awards(awards: list[dict[str, Any]]) -> Measurement:
    fed = federal_base()
    by_level = {lv: _row([a for a in awards if a["level"] == lv]) for lv in LEVELS}
    by_canton = []
    for c in sorted({a["canton"] for a in awards}):
        r = _row([a for a in awards if a["canton"] == c])
        r["canton"] = c
        r["vs_federal_count"] = ("above" if r["share_count"] > fed["share_count"] else "below"
                                 if r["share_count"] < fed["share_count"] else "equal") if r["share_count"] is not None else None
        by_canton.append(r)
    ranked = [r["share_count"] for r in by_canton if r["notices"] >= MIN_CANTON]
    qt = P.quantile_table(ranked) if ranked else {}
    pooled = _row(awards)
    by_cpv: dict[str, list] = defaultdict(list)
    for a in awards:
        by_cpv[(a["order_type"] or "n/a")].append(a)
    by_type = {k: _row(v) for k, v in sorted(by_cpv.items())}
    by_year = {y: _row([a for a in awards if (a["published"] or "")[:4] == y])
               for y in sorted({(a["published"] or "")[:4] for a in awards} - {""})}
    cantonal_only = _row([a for a in awards if a["level"] in ("cantonal", "communal")])

    results = {
        "pooled_cantons_and_municipalities": pooled,
        "pooled_core_authorities_cantonal_and_communal_only": cantonal_only,
        "by_level": by_level, "by_canton": by_canton, "by_order_type": by_type, "by_year": by_year,
        "federal_base": fed,
        "difference_pooled_vs_federal_pp": (round((pooled["share_count"] - fed["share_count"]) * 100, 2)
                                            if pooled["share_count"] is not None else None),
        "cantons_above_federal_share": sum(1 for r in by_canton if r["vs_federal_count"] == "above"),
        "cantons_below_federal_share": sum(1 for r in by_canton if r["vs_federal_count"] == "below"),
    }
    claim = ("A high direct-award share in cantonal and municipal procurement indicates that competition is "
             "being avoided.")
    base = {
        "claim_refuted_or_tested": claim,
        "population": f"{len([1 for r in by_canton if r['notices'] >= MIN_CANTON])} cantons with >= {MIN_CANTON} notices",
        "canton_share_by_count_quantiles": qt,
        "federal_pooled_share_count": fed["share_count"],
        "federal_pooled_share_value": fed["share_value"],
        "note": ("The federal list publishes every contract above CHF 50\u2019000 whatever the procedure; simap carries "
                 "only notices that the cantonal law (IVöB) makes publishable. The two shares are read side by side "
                 "as a reference, not as a like-for-like rate."),
    }
    return Measurement(
        name="simap_direct_awards",
        question="How large is the direct-award share among cantonal and municipal award notices on simap.ch, "
                 "how does it compare with the federal contract list, and how many direct awards state a legal ground?",
        method=("Per notice (a lot counts as its own notice): share with procedure 'direct' by count and by CHF "
                "value (notices with a stated value only), per authority level and canton; share of direct awards "
                "whose free-text justification cites an article (the ground is not a structured field). Compared "
                "with the federal pooled share of direct awards (measurement of federal procurement). Cantons with fewer than "
                f"{MIN_CANTON} notices get no place in the quantile table. Deterministic."),
        coverage={"records": len(awards), "window": read_doc().get("window"),
                  "by_canton": {r["canton"]: r["notices"] for r in by_canton},
                  "by_level": {lv: by_level[lv]["notices"] for lv in LEVELS},
                  "min_canton_notices": MIN_CANTON},
        results=results, base_rate=base,
        claims_tested=[ClaimTested(
            claim=claim, source=f"{CLAIM_URL} (Finanzkontrolle Kanton Zürich, Tätigkeitsbericht 2023; "
                                "individual audits report values set just below the direct-award threshold)",
            verdict="inconclusive",
            why=("The share counts a procedure type among published notices. Direct awards are lawful on listed "
                 "grounds (IVöB Art. 21) and below the thresholds, and the notice does not say which threshold "
                 "applied, so a high share cannot be told apart from lawful use. The comparison with the federal "
                 "list shows whether the cantonal and municipal level sits above or below it; it does not show that "
                 "any award was avoidable. The audit finding concerns individual contracts, which a share does not "
                 "reach."))],
        caveats=[
            "Publication duty depends on thresholds and cantonal law. Awards below the thresholds are not on simap; "
            "direct awards below them, the most common kind, are mostly absent. The share is therefore a share of "
            "published notices, not of all awards.",
            "Direct awards above the thresholds are published; open and selective awards are published with the "
            "tender. The mix of what is published differs by canton and over time (IVöB 2019 entered into force "
            "canton by canton).",
            "Platform relaunched 2024-07-01; this measurement reads only the platform window. Earlier notices "
            "(archiv.simap.ch) are read in the separate time series of direct awards. The window is short and the last "
            "weeks are incomplete.",
            "A project is listed by its newest publication; a project whose award was followed by a later "
            "publication (correction, abandonment) is not counted as an award.",
            "The legal ground is read from free text by pattern (article citation in German, French or Italian): a "
            "justification that names a ground without an article, or in other words, counts as 'not stated', and "
            "so does an empty justification (counted separately). The share is a lower bound of stated grounds.",
            "Values are as published, VAT treatment differs between notices, lot notices count per lot, and some "
            "notices carry no value.",
            "Authorities are not classified by size or mandate; level comes from the simap institution tree.",
            "The federal base is a different list (CHF 50\u2019000 and above, central administration, 2021-2023).",
            "Suppliers not identifiable as legal persons are not named in the file and "
            "play no part here.",
        ],
        sources=SOURCES, reproducibility=REPRO)


# ---------------------------------------------------------------- archive time series

def _value_share_estimate(rs: list[dict[str, Any]], seed: int) -> dict[str, Any]:
    """Direct share by value for the archive, from the fixed 1-in-10 sample of all notices that has detail.

    estimate = sum of direct values / sum of all values over the sampled notices with a value; 95% interval by
    bootstrap over those notices (fixed seed)."""
    sv = [(r["procedure"] == "direct", r["value_chf"]) for r in rs if r.get("detail") and r["value_chf"] is not None]
    nd = sum(1 for is_d, _ in sv if is_d)
    out = {"sample_valued": len(sv), "sample_direct_valued": nd}
    tot = sum(v for _, v in sv)
    if nd == 0 or tot <= 0:
        return {"share_value_estimate": None, "ci_low": None, "ci_high": None, **out}

    def est(sample: list[tuple[bool, float]]) -> float:
        t = sum(v for _, v in sample)
        return sum(v for is_d, v in sample if is_d) / t if t else 0.0

    rng = random.Random(seed)
    boots = sorted(est([rng.choice(sv) for _ in sv]) for _ in range(BOOT))
    return {"share_value_estimate": round(est(sv), 4), "ci_low": round(boots[int(0.025 * BOOT)], 4),
            "ci_high": round(boots[int(0.975 * BOOT) - 1], 4), **out}


def _arch_row(rs: list[dict[str, Any]], seed: int) -> dict[str, Any]:
    d = sum(1 for r in rs if r["procedure"] == "direct")
    ci = wilson(d, len(rs))
    row = {"notices": len(rs), "direct": d, "share_count": round(d / len(rs), 4) if rs else None,
           "share_count_ci": [round(ci[0], 4), round(ci[1], 4)] if ci else None}
    row.update(_value_share_estimate(rs, seed))
    return row


def _platform_row(rs: list[dict[str, Any]]) -> dict[str, Any]:
    r = _row(rs)
    ci = wilson(r["direct"], r["notices"])
    return {"notices": r["notices"], "direct": r["direct"], "share_count": r["share_count"],
            "share_count_ci": [round(ci[0], 4), round(ci[1], 4)] if ci else None, "share_value": r["share_value"]}


def _direct(rs: list[dict[str, Any]]) -> int:
    return sum(1 for r in rs if r["procedure"] == "direct")


def _split(rs: list[dict[str, Any]]) -> dict[str, Any]:
    return {"notices": len(rs), "direct": _direct(rs), "share_count": round(_direct(rs) / len(rs), 4) if rs else None}


def timeseries(archive: dict[str, Any], platform: list[dict[str, Any]]) -> Measurement:
    arch = archive["awards"]
    seed = 0
    rows: list[dict[str, Any]] = []
    for y in sorted({(a["published"] or "")[:4] for a in arch} - {""}):
        for lv in ("all", *LEVELS):
            sel = [a for a in arch if (a["published"] or "")[:4] == y and (lv == "all" or a["level"] == lv)]
            seed += 1
            rows.append({"year": int(y), "source": "archive", "level": lv, **_arch_row(sel, seed)})
    for y in sorted({(a["published"] or "")[:4] for a in platform} - {""}):
        for lv in ("all", *LEVELS):
            sel = [a for a in platform if (a["published"] or "")[:4] == y and (lv == "all" or a["level"] == lv)]
            rows.append({"year": int(y), "source": "platform", "level": lv, **_platform_row(sel)})
    pooled = _arch_row(arch, 999)

    # IVöB 2019 per dated canton: before / after the in-force date, within the archive window.
    ivoeb = []
    for c, day in IVOEB_2019.items():
        pre = [a for a in arch if a["canton"] == c and a["published"] < day]
        post = [a for a in arch if a["canton"] == c and a["published"] >= day]
        oth_pre = [a for a in arch if a["canton"] not in IVOEB_2019 and a["published"] < day]
        oth_post = [a for a in arch if a["canton"] not in IVOEB_2019 and a["published"] >= day]
        ivoeb.append({
            "canton": c, "in_force": day, "before": _split(pre), "after": _split(post),
            "change": newcombe_diff(_direct(pre), len(pre), _direct(post), len(post)),
            "other_cantons_same_split": {
                "before": _split(oth_pre), "after": _split(oth_post),
                "change": newcombe_diff(_direct(oth_pre), len(oth_pre), _direct(oth_post), len(oth_post))},
        })
    yearly = [r for r in rows if r["level"] == "all" and r["source"] == "archive"]
    shares = [r["share_count"] for r in yearly if r["share_count"] is not None]
    claim = ("A high direct-award share in cantonal and municipal procurement indicates that competition is "
             "being avoided.")
    results = {"by_year_and_level": rows, "archive_pooled": pooled, "ivoeb_2019_by_canton": ivoeb,
               "ivoeb_dated_cantons": IVOEB_2019, "ivoeb_source": IVOEB_SOURCE,
               "archive_window": archive.get("window"), "sample_modulus": archive.get("sample_modulus")}
    return Measurement(
        name="simap_direct_awards_timeseries",
        question="How did the direct-award share among cantonal and municipal award notices move before the "
                 "simap relaunch (archiv.simap.ch, 2021 to mid-2024) and after it, and did it change where the "
                 "IVöB 2019 is dated to have entered into force?",
        method=("Archive notices (type Zuschlag, one record per notice) and platform notices (one record per lot) "
                "grouped by publication year and authority level; share of direct awards by count with Wilson 95% "
                "intervals (full listing). The value share is an estimate: details were read for a fixed "
                "1-in-10 sample of all notices, so it is direct value over total value in that sample with a "
                "bootstrap 95% interval (fixed seed). IVöB 2019: share before and after the "
                "in-force date in the archive window for the cantons whose date was read from a source, difference "
                "with Newcombe 95% interval, beside the same split for all other cantons. Deterministic."),
        coverage={"archive_records": len(arch), "archive_with_detail": sum(1 for a in arch if a.get("detail")),
                  "archive_window": archive.get("window"), "platform_records": len(platform),
                  "by_canton_archive": {c: sum(1 for a in arch if a["canton"] == c)
                                        for c in sorted({a["canton"] for a in arch})}},
        results=results,
        base_rate={"claim_refuted_or_tested": claim,
                   "population": "cantonal and municipal award notices on simap, archive window",
                   "archive_yearly_share_count_range": [min(shares), max(shares)] if shares else None,
                   "archive_pooled_share_count": pooled["share_count"],
                   "note": ("The share is read as a reference for what the published notices contain, not as a rate "
                            "of avoidable awards: the notice does not say which threshold or exception applied.")},
        claims_tested=[ClaimTested(
            claim=claim, source=f"{CLAIM_URL} (Finanzkontrolle Kanton Zürich, Tätigkeitsbericht 2023)",
            verdict="inconclusive",
            why=("The earlier years show how the direct-award share of published notices behaved over time and "
                 "across the IVöB 2019 dates, the only breaks the data can be read against. A share of a "
                 "procedure type among published notices does not separate lawful use (below the thresholds, "
                 "listed exceptions) from avoidable use, in any year; the longer series does not add the missing "
                 "step, so the verdict stays open."))],
        caveats=[
            "The archive and the platform count differently (archive: one record per notice, platform: one per lot) "
            "and the platform was rebuilt on 2024-07-01; shares are not joined across that break.",
            "Archive details were read for a fixed 1-in-10 sample of all notices; count shares use every listed "
            "notice, value shares are estimates from the sample with the bootstrap interval given.",
            "Archive records carry the canton and level of the search filter that listed them (authority tree of the "
            "old platform), not a field of the notice.",
            "IVöB 2019 dates are known only for the cantons listed in the results (article of 2022-04-19); the "
            "window starts 2021-01-01, so the period before is short for Aargau and no canton that entered earlier "
            "can be tested. Other changes (law, thresholds, publication habits) move at the same time, so a change "
            "in the share is not attributed to the agreement.",
            "Publication duty depends on thresholds and cantonal law; awards below them are mostly absent.",
            "Values as published, VAT treatment differs, sampled notices without a value are left out of the value share.",
            "A canton's share is computed over its published notices only; small cantons have wide intervals.",
        ],
        sources=SOURCES, reproducibility=REPRO)


def run() -> list[Measurement]:
    out = [direct_awards(load())]
    archive = read_archive()
    if archive is not None:
        out.append(timeseries(archive, load()))
    return out
