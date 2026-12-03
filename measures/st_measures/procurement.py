"""Procurement measurements over the federal contract list (Art. 48 BöB / Art. 27 VöB).

Input: harvest/public/data/procurement.json (30,624 contracts above CHF 50,000, 2021-2023).
Three measurements, each reading its numbers against a base rate and naming the claim it tests:

  procurement_direct_awards         direct-award share per awarding unit / department
  procurement_threshold_bunching    contract values just below vs just above procedure thresholds
  procurement_supplier_concentration  supplier HHI, top-supplier share, repeat direct awards

Only public bodies (awarding units, departments) and organisations are named. A contract whose
supplier is not identifiable as a legal entity carries no supplier name in the source file ("withheld");
such contracts count in everything that does not need a supplier name and are left out of everything that does.

Thresholds (CHF) verified against the official BöB text, Anhang 4 (SR 172.056.1), consolidated
versions in force 2021-01-01 and 2022-01-01 (valid for 2022/23) and 2024-01-01 (valid 2024/25),
retrieved from fedlex.admin.ch; the figures that matter here are identical in all three.
"""

from __future__ import annotations

import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .envelope import REPO_ROOT, ClaimTested, Measurement

DATA = REPO_ROOT / "harvest" / "public" / "data" / "procurement.json"
FINDINGS = REPO_ROOT / "harvest" / "public" / "data" / "procurement_findings.json"
REPRO = "PYTHONPATH=measures python -m st_measures.cli --only procurement"
SOURCES = ["bkb_procurement", "fedlex"]

DIRECT = "freihändiges verfahren"
MIN_UNIT_CONTRACTS = 20  # units below this are listed in coverage but not ranked or in the base rate
MIN_UNIT_DIRECT = 10
TOP_N = 25
SEED = 20240611
QUANTILES = (0, 5, 10, 25, 50, 75, 90, 95, 100)

# BöB Anhang 4, section 2 (outside the treaty area) and 1 (treaty area). The data does not carry
# the category (supplies / services / construction) or the legal basis, so every threshold is
# applied to all contracts and tested separately; each one is binding only for a subset.
def _chf(n: int) -> str:
    return f"{n:,}".replace(",", "\u2019")


_n = _chf  # a count or an amount with the Swiss thousands separator


def _pct(x: float) -> str:
    return f"{x * 100:.1f} %"


THRESHOLDS: list[dict[str, Any]] = [
    {"chf": c, "what": w.format(chf=_chf(c))} for c, w in (
        (150_000, "Einladungsverfahren ab CHF {chf}; freihändig darunter (Lieferungen, Dienstleistungen)"),
        (230_000, "offenes oder selektives Verfahren ab CHF {chf} (Lieferungen, Dienstleistungen, Einheiten nach Art. 4 Abs. 1)"),
        (300_000, "Einladungsverfahren ab CHF {chf}; freihändig darunter (Bauleistungen)"),
        (2_000_000, "offenes oder selektives Verfahren ab CHF {chf} (Bauleistungen, ausserhalb des Staatsvertragsbereichs)"),
        (8_700_000, "offenes oder selektives Verfahren ab CHF {chf} (Bauleistungen, Staatsvertragsbereich)"))
]
# Non-threshold reference values: windows stay >= CHF 50k (list truncation) and avoid the real
# thresholds' fitting windows. Includes round numbers (500k, 1M) on purpose: round values attract
# mass for reasons unrelated to procedure thresholds, and the base rate should include that.
PLACEBOS = [75_000, 90_000, 450_000, 500_000, 600_000, 800_000, 1_000_000, 1_200_000,
            1_500_000, 3_000_000, 4_000_000, 5_000_000]
BIN = 0.05  # relative bin width
KS_FIT = [-6, -5, -4, -3, -2, 1, 2, 3, 4, 5]  # bins used for the smooth trend
K_BELOW, K_ABOVE = -1, 0  # the two tested windows: [0.95T, T) and [T, 1.05T)
BOOT = 500

NP_LABEL = "natural-person sole trader"
_ORG_WORDS = {
    "ag", "sa", "gmbh", "sàrl", "sarl", "sagl", "ltd", "inc", "llc", "kg", "co", "cie", "spa",
    "srl", "bv", "nv", "plc", "se", "ab", "as", "oy", "gbr", "ug", "mbh", "stiftung", "fondation",
    "fondazione", "verband", "association", "verein", "genossenschaft", "arge", "groupement",
    "gruppe", "group", "institut", "institute", "universität", "université", "hochschule", "eth",
    "epfl", "schweiz", "suisse", "svizzera", "swiss", "switzerland", "bund", "kanton", "canton",
    "gemeinde", "commune", "stadt", "ville", "bank", "versicherung", "assurance", "partner",
    "partners", "und", "et", "and", "e", "pro", "post", "bahn", "ingenieure", "architekten",
    "consulting", "solutions", "systems", "services", "technologies", "international", "europe",
    "kommission", "commission", "office", "amt", "fsc", "sbb", "cff",
}
_WORD = re.compile(r"^[A-ZÀ-ÖØ-Ý][a-zà-öø-ÿ'’]+(-[A-ZÀ-ÖØ-Ý][a-zà-öø-ÿ'’]+|-[a-zà-öø-ÿ]+)*$")


def looks_like_person(label: str) -> bool:
    """Conservative: 2-3 capitalised plain words, none an organisation / legal-form word."""
    toks = label.replace(",", " ").split()
    if not 2 <= len(toks) <= 3:
        return False
    if any(t.lower().strip(".") in _ORG_WORDS for t in toks):
        return False
    return all(_WORD.match(t) for t in toks)


def public_label(label: str) -> str:
    return NP_LABEL if looks_like_person(label) else label


_LEGAL_TAIL = re.compile(r"\b(ag|sa|gmbh|sàrl|sarl|sagl|ltd|inc|llc|kg|co|cie)\b\.?", re.I)


def supplier_key(label: str) -> str:
    s = _LEGAL_TAIL.sub(" ", label.lower())
    return re.sub(r"[^\w]+", " ", s).strip() or label.lower()


# ------------------------------------------------------------------ helpers

def load_coverage() -> dict[str, Any]:
    return json.loads(DATA.read_text(encoding="utf-8")).get("coverage", {})


def withheld_summary(all_contracts: list[dict[str, Any]], cov: dict[str, Any] | None = None) -> dict[str, Any]:
    """Contracts whose supplier name is not published: count, share of contracts, CHF, share of CHF.
    The CHF figure is taken from the file's coverage block when it carries one, else computed from the rows."""
    cov = cov if cov is not None else load_coverage()
    withheld = [c for c in all_contracts if not c.get("supplier")]
    n, tot = len(withheld), len(all_contracts)
    chf = cov.get("suppliers_withheld_chf") if cov.get("suppliers_withheld_contracts") == n else None
    if chf is None:
        chf = sum(c["value_chf"] for c in withheld)
    total_chf = sum(c["value_chf"] for c in all_contracts)
    return {"contracts": n, "share_of_contracts": round(n / tot, 4) if tot else 0.0, "chf": chf,
            "share_of_chf": round(chf / total_chf, 4) if total_chf else 0.0}


def _withheld_coverage(contracts: list[dict[str, Any]]) -> dict[str, Any]:
    w = withheld_summary(contracts)
    return {"contracts_with_named_supplier": len(contracts) - w["contracts"],
            "suppliers_withheld_contracts": w["contracts"],
            "suppliers_withheld_share_of_contracts": w["share_of_contracts"],
            "suppliers_withheld_chf": w["chf"], "suppliers_withheld_share_of_chf": w["share_of_chf"]}


def withheld_note(w: dict[str, Any], total: int) -> str:
    return (f"In {_n(w['contracts'])} of {_n(total)} contracts ({_pct(w['share_of_contracts'])}, worth CHF "
            f"{_n(w['chf'])}, {_pct(w['share_of_chf'])} of the value) the supplier name is not published, because "
            "the supplier is a natural person or cannot be identified as a legal entity. These contracts count in "
            "every share by procedure and value here, but they cannot be assigned to a supplier.")


def load() -> list[dict[str, Any]]:
    cs = json.loads(DATA.read_text(encoding="utf-8"))["contracts"]
    for c in cs:  # the source writes the parliament/Federal Council/Chancellery label two ways
        c["department"] = re.sub(r",\s+", ",", c["department"])
    return cs


def is_direct(c: dict[str, Any]) -> bool:
    return c["procedure"].strip().lower() == DIRECT


def quantile(xs: list[float], p: float) -> float:
    s = sorted(xs)
    if not s:
        return float("nan")
    i = (len(s) - 1) * p / 100
    lo, hi = int(i), min(int(i) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def quantile_table(xs: list[float], nd: int = 4) -> dict[str, float]:
    return {f"p{p}": round(quantile(xs, p), nd) for p in QUANTILES}


def pct_rank(xs: list[float], x: float) -> float:
    return round(100 * sum(1 for v in xs if v < x) / len(xs), 1)


def coverage(contracts: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "contracts": len(contracts),
        "total_chf": sum(c["value_chf"] for c in contracts),
        "years": sorted({c["year"] for c in contracts if c["year"]}),
        "contracts_without_year": sum(1 for c in contracts if not c["year"]),
        "units": len({c["unit"] for c in contracts}),
        "departments": len({c["department"] for c in contracts}),
        "legal_basis": f"Art. 48 BöB / Art. 27 VöB: central federal administration, contracts above CHF {_chf(50_000)}",
        "reconciles_with": "coverage block of harvest/public/data/procurement.json",
    }


# ------------------------------------------------------------------ 1. direct awards

def _share_row(cs: list[dict[str, Any]]) -> dict[str, Any]:
    d = [c for c in cs if is_direct(c)]
    tot = sum(c["value_chf"] for c in cs)
    dv = sum(c["value_chf"] for c in d)
    big = [c for c in d if c["value_chf"] >= 300_000]
    return {
        "contracts": len(cs), "direct_awards": len(d),
        "share_count": round(len(d) / len(cs), 4),
        "total_chf": tot, "direct_chf": dv, "share_value": round(dv / tot, 4) if tot else None,
        "direct_awards_from_300k": len(big),
        "direct_chf_from_300k": sum(c["value_chf"] for c in big),
    }


def direct_awards(contracts: list[dict[str, Any]]) -> Measurement:
    by_unit: dict[str, list] = defaultdict(list)
    by_dept: dict[str, list] = defaultdict(list)
    for c in contracts:
        by_unit[c["unit"]].append(c)
        by_dept[c["department"]].append(c)
    pooled = _share_row(contracts)
    pooled_by_year = {str(y): _share_row([c for c in contracts if c["year"] == y])
                      for y in sorted({c["year"] for c in contracts if c["year"]})}
    no_year = [c for c in contracts if not c["year"]]
    if no_year:  # contracts without a year in the source: the rows of the year table then add up to the total
        pooled_by_year["no_year"] = _share_row(no_year)

    rows = []
    for u, cs in by_unit.items():
        r = _share_row(cs)
        r["unit"] = u
        r["department"] = Counter(c["department"] for c in cs).most_common(1)[0][0]
        rows.append(r)
    ranked = [r for r in rows if r["contracts"] >= MIN_UNIT_CONTRACTS]
    sc = [r["share_count"] for r in ranked]
    sv = [r["share_value"] for r in ranked]
    q1, med, q3 = (quantile(sc, p) for p in (25, 50, 75))
    iqr = q3 - q1
    for r in ranked:
        r["percentile_by_count"] = pct_rank(sc, r["share_count"])
        r["percentile_by_value"] = pct_rank(sv, r["share_value"])
        r["position"] = ("above Q3+1.5*IQR" if r["share_count"] > q3 + 1.5 * iqr
                         else "above Q3" if r["share_count"] > q3
                         else "below Q1" if r["share_count"] < q1 else "within IQR")
    cols = ["unit", "department", "contracts", "direct_awards", "share_count", "share_value",
            "direct_chf", "direct_awards_from_300k", "percentile_by_count", "position"]

    def table(rs):
        return [{k: r[k] for k in cols} for r in rs[:TOP_N]]

    dept_rows = []
    for dname, cs in by_dept.items():
        r = _share_row(cs)
        r["department"] = dname
        dept_rows.append(r)
    dept_rows.sort(key=lambda r: -r["share_count"])
    dsc = [r["share_count"] for r in dept_rows]
    for r in dept_rows:
        r["percentile_by_count"] = pct_rank(dsc, r["share_count"])

    results = {
        "federal_pooled": pooled,
        "federal_pooled_by_year": pooled_by_year,
        "units_ranked": len(ranked),
        "units_not_ranked_under_min": len(rows) - len(ranked),
        "top_units_by_share_count": table(sorted(ranked, key=lambda r: (-r["share_count"], r["unit"]))),
        "top_units_by_direct_chf": table(sorted(ranked, key=lambda r: (-r["direct_chf"], r["unit"]))),
        "departments": dept_rows,
        "units_above_q3_plus_1_5_iqr": sorted(r["unit"] for r in ranked if r["position"] == "above Q3+1.5*IQR"),
    }
    base = {
        "claim_refuted_or_tested": "A high direct-award share in a unit indicates that competition is being circumvented.",
        "population": f"{len(ranked)} awarding units with >= {MIN_UNIT_CONTRACTS} contracts (all contracts count, whether or not the supplier name is published)",
        "unit_share_by_count_quantiles": quantile_table(sc),
        "unit_share_by_value_quantiles": quantile_table(sv),
        "median_share_count": round(med, 4), "q1": round(q1, 4), "q3": round(q3, 4), "iqr": round(iqr, 4),
        "federal_pooled_share_count": pooled["share_count"],
        "federal_pooled_share_value": pooled["share_value"],
        "note": "Direct award below CHF 150k (supplies/services) or CHF 300k (construction) is the "
                "standard procedure, not an exception (BöB Anhang 4). Only direct awards above those "
                "values need an Art. 21 ground; the count of direct awards from CHF 300\u2019000 is the conservative count.",
    }
    m = Measurement(
        name="procurement_direct_awards",
        question="How large is the direct-award (freihändig) share per awarding unit and department, "
                 "and where does each unit sit in the federal distribution?",
        method=("Share of contracts with procedure 'Freihändiges Verfahren', by count and by CHF value, per "
                f"unit and department; units with >= {MIN_UNIT_CONTRACTS} contracts form the base-rate "
                "distribution (quantiles, IQR, percentile rank, Tukey fence). Deterministic, no randomness."),
        coverage={**coverage(contracts), "units_ranked": len(ranked), "min_unit_contracts": MIN_UNIT_CONTRACTS,
                  **_withheld_coverage(contracts)},
        results=results, base_rate=base,
        claims_tested=[ClaimTested(
            claim="A high direct-award share in a unit indicates that competition is being circumvented.",
            source="hypothesis",
            verdict="inconclusive",
            why=("The share is a count of a procedure type. Art. 21 BöB makes direct awards lawful for sole "
                 "suppliers, follow-on contracts, urgency, no bids received and other grounds, and below the "
                 "Anhang 4 values it is the normal procedure; the published list carries no exception ground. "
                 "A high share therefore cannot be separated from lawful use, and units with many follow-on "
                 "or single-source needs are expected to sit high. The base rate shows where a unit sits "
                 "relative to peers, not whether any award was avoidable."))],
        caveats=[
            "Art. 21 BöB exception ground (sole supplier, follow-on, urgency, exchange of existing goods, "
            "etc.) is not in the data, so lawful and avoidable direct awards are indistinguishable here.",
            "Contract value is as published (may be total value over several years or include options); "
            "category (supplies/services/construction) is not given, so the CHF 150k/300k line cannot be "
            "applied per contract with certainty.",
            "Units differ in mandate: defence procurement, real estate and IT units face structurally "
            "different markets; a peer comparison across all units is a coarse base rate.",
            "Central federal administration only; cantons, municipalities and publicly owned companies "
            f"are outside the list. Contracts below CHF {_chf(50_000)} are not published.",
            withheld_note(withheld_summary(contracts), len(contracts)),
            "Value shares are dominated by a few large contracts; count and value shares are both given.",
        ],
        sources=SOURCES, reproducibility=REPRO)
    return m


# ------------------------------------------------------------------ 2. threshold bunching

def _ols_predict(xs: list[int], ys: list[float], at: list[int]) -> list[float]:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return [my + b * (a - mx) for a in at]


def _window_stats(values: list[int], t: float) -> dict[str, Any] | None:
    """Observed vs trend-expected counts in [0.95T,T) and [T,1.05T)."""
    counts = {k: 0 for k in range(-6, 6)}
    for v in values:
        k = int((v / t - 1) // BIN) if v >= t else -int(((t - v) / t) // BIN) - 1
        if k in counts:
            counts[k] += 1
    # log-linear trend: OLS on log(count + 0.5), a convex decline is common for value densities
    lp = _ols_predict(KS_FIT, [math.log(counts[k] + 0.5) for k in KS_FIT], [K_BELOW, K_ABOVE])
    exp_b, exp_a = (math.exp(v) - 0.5 for v in lp)
    ob, oa = counts[K_BELOW], counts[K_ABOVE]
    if exp_b <= 0 or exp_a <= 0:
        return None
    return {"obs_below": ob, "obs_above": oa, "exp_below": round(exp_b, 1), "exp_above": round(exp_a, 1),
            "rel_excess_below": ob / exp_b - 1, "rel_excess_above": oa / exp_a - 1,
            "contrast": (ob / exp_b) - (oa / exp_a),
            "n_fit_bins": sum(counts[k] for k in KS_FIT)}


def _window_values(contracts: list[dict[str, Any]], t: float) -> list[int]:
    lo, hi = t * (1 + BIN * -6), t * (1 + BIN * 6)
    return [c["value_chf"] for c in contracts if lo <= c["value_chf"] < hi]


def _round(x: float | None, nd: int = 3) -> float | None:
    return None if x is None else round(x, nd)


def threshold_bunching(contracts: list[dict[str, Any]]) -> Measurement:
    rng = random.Random(SEED)
    rows, placebo_rows = [], []
    for th in THRESHOLDS:
        t = th["chf"]
        vals = _window_values(contracts, t)
        s = _window_stats(vals, t)
        row: dict[str, Any] = {"threshold_chf": t, "applies_to": th["what"], "contracts_in_window": len(vals)}
        win = [c for c in contracts if 0.95 * t <= c["value_chf"] < 1.05 * t]
        row["direct_award_share_below_window"] = _round(
            sum(is_direct(c) for c in win if c["value_chf"] < t) / max(1, sum(c["value_chf"] < t for c in win)), 3)
        row["direct_award_share_above_window"] = _round(
            sum(is_direct(c) for c in win if c["value_chf"] >= t) / max(1, sum(c["value_chf"] >= t for c in win)), 3)
        row["contracts_exactly_at_threshold"] = sum(c["value_chf"] == t for c in contracts)
        row["contracts_within_1pct_below"] = sum(0.99 * t <= c["value_chf"] < t for c in contracts)
        if s is None:
            row["note"] = "trend not estimable"
        else:
            boots_b, boots_a, boots_c = [], [], []
            for _ in range(BOOT):
                b = _window_stats(rng.choices(vals, k=len(vals)), t)
                if b:
                    boots_b.append(b["rel_excess_below"])
                    boots_a.append(b["rel_excess_above"])
                    boots_c.append(b["contrast"])
            row.update({
                "observed_below_0_95_to_T": s["obs_below"], "expected_below_from_trend": s["exp_below"],
                "observed_above_T_to_1_05": s["obs_above"], "expected_above_from_trend": s["exp_above"],
                "rel_excess_below": _round(s["rel_excess_below"]),
                "rel_excess_below_ci95": [_round(quantile(boots_b, 2.5)), _round(quantile(boots_b, 97.5))],
                "rel_excess_above": _round(s["rel_excess_above"]),
                "rel_excess_above_ci95": [_round(quantile(boots_a, 2.5)), _round(quantile(boots_a, 97.5))],
                "contrast_below_minus_above": _round(s["contrast"]),
                "contrast_ci95": [_round(quantile(boots_c, 2.5)), _round(quantile(boots_c, 97.5))],
                "bootstrap_resamples": BOOT,
            })
            row["_stat"] = s["contrast"]
            row["_lo"] = quantile(boots_c, 2.5)
        rows.append(row)

    for p in PLACEBOS:
        if p * (1 + BIN * -6) < 50_000:
            continue
        vals = _window_values(contracts, p)
        s = _window_stats(vals, p)
        if s is None:
            continue
        placebo_rows.append({"placebo_chf": p, "contracts_in_window": len(vals),
                             "obs_below": s["obs_below"], "exp_below": s["exp_below"],
                             "rel_excess_below": _round(s["rel_excess_below"]),
                             "rel_excess_above": _round(s["rel_excess_above"]),
                             "contrast_below_minus_above": _round(s["contrast"])})
    pb = [r["contrast_below_minus_above"] for r in placebo_rows]
    pb_a = [r["rel_excess_above"] for r in placebo_rows]
    p95 = quantile(pb, 95)
    for r in rows:
        if "_stat" in r:
            r["placebos_with_equal_or_larger_contrast"] = sum(1 for v in pb if v >= r["_stat"])
            r["contrast_exceeds_placebo_p95_and_ci_above_zero"] = bool(r["_stat"] > p95 and r["_lo"] > 0)
            r["both_windows_above_trend"] = bool(r["rel_excess_below_ci95"][0] > 0 and r["rel_excess_above_ci95"][0] > 0)
    local_peaks = [r["threshold_chf"] for r in rows if r.get("both_windows_above_trend")]
    signals = [r["threshold_chf"] for r in rows if r.get("contrast_exceeds_placebo_p95_and_ci_above_zero")]
    for r in rows:
        r.pop("_stat", None)
        r.pop("_lo", None)

    if signals:
        verdict = "inconclusive"
        why = (f"At CHF {', '.join(_chf(s) for s in signals)} the contrast (observed/expected just below minus "
               "observed/expected just above) exceeds the placebo 95th percentile with a bootstrap interval above zero; "
               "that is a density pattern, not evidence of splitting or pricing intent. Rounded budgets, "
               "framework ceilings and the unknown contract category produce the same pattern, and the "
               "data do not link split contracts to each other.")
    else:
        verdict = "not supported"
        peak = (f" At CHF {', '.join(_chf(x) for x in local_peaks)} both windows sit above the trend, a local "
                "peak on both sides of the line (consistent with round-value pricing), not a shift across it."
                if local_peaks else "")
        why = ("At none of the tested thresholds does the below-minus-above contrast (observed/expected just below "
               "minus observed/expected just above) exceed the placebo 95th percentile with a bootstrap "
               "interval above zero. A splitting or under-pricing pattern would shift mass from above to "
               "below the threshold; this list shows no such shift beyond what non-threshold values show. Absence in the "
               "density does not exclude individual cases of splitting.") + peak
    m = Measurement(
        name="procurement_threshold_bunching",
        question="Is there more mass in contract values just below the legal procedure thresholds than a "
                 "smooth trend predicts, compared with non-threshold values?",
        method=(f"Relative 5% bins around threshold T (k=-6..5; k=-1 is [0.95T,T), k=0 is [T,1.05T)). "
                f"Trend = log-linear OLS through log(count+0.5) in bins {KS_FIT} (the two tested bins excluded), "
                "predicted into the two excluded bins. Effects = observed/expected - 1 per window and "
                "contrast = obs/exp below minus obs/exp above (mass shifted from above to below). Interval = percentile "
                f"bootstrap, {BOOT} resamples of contracts in the window, with a fixed random seed. "
                "Placebo = same statistic at non-threshold values."),
        coverage={**coverage(contracts), "thresholds_tested": [t["chf"] for t in THRESHOLDS],
                  "placebo_values": [r["placebo_chf"] for r in placebo_rows]},
        results={"thresholds": rows, "thresholds_exceeding_placebo_p95": signals, "thresholds_with_local_peak_both_sides": local_peaks, "seed": SEED},
        base_rate={
            "claim_refuted_or_tested": "Contracts are split or priced to stay just under procedure thresholds.",
            "placebo_contrast_quantiles": quantile_table(pb, 3),
            "placebo_rel_excess_above_quantiles": quantile_table(pb_a, 3),
            "placebo_rel_excess_below_quantiles": quantile_table([r["rel_excess_below"] for r in placebo_rows], 3),
            "placebo_p95_contrast": round(p95, 3),
            "placebos": placebo_rows,
            "note": "Placebo values include round numbers (500k, 1M) which attract mass independent of "
                    "procedure thresholds.",
        },
        claims_tested=[ClaimTested(
            claim="Contracts are split or priced to stay just under procedure thresholds.",
            source="hypothesis", verdict=verdict, why=why)],
        caveats=[
            "Thresholds from BöB Anhang 4 (fedlex.admin.ch, versions in force 2021-01-01 and 2022-01-01, "
            "valid 2022/23; 2024-01-01 identical for these figures): Einladungsverfahren from CHF 150\u2019000 "
            "(supplies, services) and CHF 300\u2019000 (construction); open/selective from CHF 230\u2019000 "
            "(supplies, services), CHF 2\u2019000\u2019000 (construction outside treaty area), CHF 8\u2019700\u2019000 "
            "(construction in treaty area). Higher supplies/services thresholds (CHF 640\u2019000 and 700\u2019000) "
            "for other contracting authorities are not tested; they were not applied because the unit "
            "type per contract is not in the data.",
            "The 2021 list falls under the 2020/21 values, identical here; thresholds are CHF values "
            "excluding VAT in law, while the published value's VAT treatment is not stated.",
            "Contract category and treaty status are not in the data, so each threshold applies to an "
            "unknown subset of the contracts in its window.",
            "Published value may be total multi-year value or include options; estimated procurement "
            "value (the legal test) can differ from the awarded value.",
            "Split contracts would be published as separate rows with no link; the test sees only "
            "the value density.",
            f"The list starts at CHF {_chf(50_000)}; windows below CHF {_chf(50_000)} are not observable and counts in "
            "the windows around CHF 2 million and CHF 8.7 million are small, so intervals are wide.",
            "Round-number budgets produce mass at and just under round thresholds without any "
            "procedural motive; placebo values partly control for this.",
        ],
        sources=SOURCES, reproducibility=REPRO)
    return m


# ------------------------------------------------------------------ 3. supplier concentration

def _hhi(values: list[float]) -> float:
    tot = sum(values)
    return sum((v / tot) ** 2 for v in values) if tot else 0.0


def _count_repeat_pairs(unit_slots: dict[str, list[tuple[int, Any]]]) -> int:
    n = 0
    for slots in unit_slots.values():
        years: dict[Any, set[int]] = defaultdict(set)
        for y, s in slots:
            if y:
                years[s].add(y)
        n += sum(1 for ys in years.values() if len(ys) >= 2)
    return n


SIMS = 200


_NUM_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def _words(n: int) -> str:
    return _NUM_WORDS.get(n, str(n))


def _units(units: list[str]) -> str:
    return "unit " + ", ".join(units) if len(units) == 1 else "units " + ", ".join(units)


def supplier_concentration(all_contracts: list[dict[str, Any]]) -> Measurement:
    # Rows whose supplier is withheld (a natural person or not identifiable as a legal entity: supplier null)
    # are left out of HHI, top-supplier and repeat-pair logic. They are never merged into one "supplier".
    contracts = [c for c in all_contracts if c.get("supplier")]
    withheld = [c for c in all_contracts if not c.get("supplier")]
    years = sorted({c["year"] for c in all_contracts if c["year"]})
    no_year_rows = [c for c in all_contracts if not c["year"]]
    no_year = len(no_year_rows)
    no_year_units = sorted({c["unit"] for c in no_year_rows})
    wsum = withheld_summary(all_contracts)
    label_of: dict[str, str] = {}
    for c in contracts:
        k = supplier_key(c["supplier"])
        c["_sk"] = k
        label_of.setdefault(k, c["supplier"])
    by_unit: dict[str, list] = defaultdict(list)
    for c in contracts:
        by_unit[c["unit"]].append(c)

    rows = []
    for u, cs in by_unit.items():
        sv: dict[str, int] = defaultdict(int)
        for c in cs:
            sv[c["_sk"]] += c["value_chf"]
        h = _hhi(list(sv.values()))
        d = [c for c in cs if is_direct(c)]
        dv: dict[str, int] = defaultdict(int)
        for c in d:
            dv[c["_sk"]] += c["value_chf"]
        row: dict[str, Any] = {"unit": u, "department": Counter(c["department"] for c in cs).most_common(1)[0][0],
                               "contracts": len(cs), "suppliers": len(sv), "hhi_value": round(h, 4),
                               "effective_suppliers": round(1 / h, 1) if h else None,
                               "direct_awards": len(d)}
        if len(d) >= MIN_UNIT_DIRECT:
            top, topv = max(dv.items(), key=lambda kv: (kv[1], kv[0]))
            row["top_direct_supplier"] = public_label(label_of[top])
            row["top_direct_supplier_share_of_direct_chf"] = round(topv / sum(dv.values()), 4)
        rows.append(row)
    ranked = [r for r in rows if r["contracts"] >= MIN_UNIT_CONTRACTS]
    all_by_unit = Counter(c["unit"] for c in all_contracts)
    n_units_all = sum(1 for n in all_by_unit.values() if n >= MIN_UNIT_CONTRACTS)
    hh = [r["hhi_value"] for r in ranked]
    topr = [r for r in ranked if "top_direct_supplier_share_of_direct_chf" in r]
    ts = [r["top_direct_supplier_share_of_direct_chf"] for r in topr]
    for r in ranked:
        r["hhi_percentile"] = pct_rank(hh, r["hhi_value"])
    for r in topr:
        r["top_share_percentile"] = pct_rank(ts, r["top_direct_supplier_share_of_direct_chf"])
    hcols = ["unit", "department", "contracts", "suppliers", "hhi_value", "effective_suppliers", "hhi_percentile"]
    tcols = ["unit", "department", "direct_awards", "top_direct_supplier",
             "top_direct_supplier_share_of_direct_chf", "top_share_percentile"]

    # repeat direct awards: pair (unit, supplier) with direct awards in >= 2 distinct years
    direct = [c for c in contracts if is_direct(c)]
    obs_slots: dict[str, list] = defaultdict(list)
    for c in direct:
        obs_slots[c["unit"]].append((c["year"], c["_sk"]))
    obs_pairs = _count_repeat_pairs(obs_slots)
    pair_years: dict[tuple[str, str], set[int]] = defaultdict(set)
    pair_stats: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    for c in direct:
        key = (c["unit"], c["_sk"])
        if c["year"]:
            pair_years[key].add(c["year"])
        pair_years.setdefault(key, set())
        pair_stats[key][0] += 1
        pair_stats[key][1] += c["value_chf"]
    rep = [(k, ys) for k, ys in pair_years.items() if len(ys) >= 2]
    rep.sort(key=lambda kv: (-pair_stats[kv[0]][1], kv[0]))
    rep_table = [{"unit": u, "supplier": public_label(label_of[s]), "years": sorted(ys),
                  "direct_awards": pair_stats[(u, s)][0], "direct_chf": pair_stats[(u, s)][1]}
                 for (u, s), ys in rep[:TOP_N]]
    rep_chf = sum(pair_stats[k][1] for k, _ in rep)

    # nulls: each unit keeps its direct-award slots (with their years); the supplier of each slot is
    # drawn from the pooled direct-award supplier popularity (global), or from the popularity within
    # the same department (department null: keeps supplier specialisation by domain).
    dept_of = {u: Counter(c["department"] for c in cs).most_common(1)[0][0] for u, cs in by_unit.items()}
    pool_global = [c["_sk"] for c in direct]
    pool_dept: dict[str, list[str]] = defaultdict(list)
    for c in direct:
        pool_dept[dept_of[c["unit"]]].append(c["_sk"])
    rng = random.Random(SEED)
    sims_g, sims_d = [], []
    for _ in range(SIMS):
        g = {u: [(y, s2) for (y, _), s2 in zip(sl, rng.choices(pool_global, k=len(sl)))] for u, sl in obs_slots.items()}
        d = {u: [(y, s2) for (y, _), s2 in zip(sl, rng.choices(pool_dept[dept_of[u]], k=len(sl)))]
             for u, sl in obs_slots.items()}
        sims_g.append(_count_repeat_pairs(g))
        sims_d.append(_count_repeat_pairs(d))

    def summ(sims: list[int]) -> dict[str, Any]:
        return {"mean": round(sum(sims) / len(sims), 1), "p2_5": quantile(sims, 2.5), "p97_5": quantile(sims, 97.5),
                "observed_over_mean": round(obs_pairs / (sum(sims) / len(sims)), 2),
                "sims_ge_observed": sum(1 for v in sims if v >= obs_pairs)}

    null_g, null_d = summ(sims_g), summ(sims_d)
    if obs_pairs <= null_d["p97_5"]:
        verdict = "not supported"
        why = (f"Observed unit-supplier pairs with direct awards in two or more years ({obs_pairs}) are "
               f"{null_g['observed_over_mean']}x the all-federal shuffle mean ({null_g['mean']}) and below the "
               f"department-level shuffle mean ({null_d['mean']}), which keeps each unit's direct-award count and "
               f"the supplier popularity in its department. {null_g['sims_ge_observed']} of {SIMS} all-federal and "
               f"{null_d['sims_ge_observed']} of {SIMS} department-level simulations reach or exceed the observed count. "
               "Repetition is what chance plus domain "
               "specialisation produce; it does not exceed that, so it cannot by itself show a "
               "relationship beyond ordinary continuity.")
    else:
        verdict = "inconclusive"
        why = (f"Observed repeat pairs ({obs_pairs}) exceed both shuffle nulls (global mean "
               f"{null_g['mean']}, department mean {null_d['mean']}), so repetition is not explained by "
               "supplier popularity or department specialisation alone. A repeat, though, is also what a "
               "sole supplier, a follow-on contract or an ongoing service relationship (Art. 21 BöB) "
               "produces lawfully, and the data carry no exception ground; excess repetition shows "
               "continuity, not privilege.")
    m = Measurement(
        name="procurement_supplier_concentration",
        question="How concentrated are suppliers per awarding unit, how much direct-award value goes to a "
                 "unit's top supplier, and how often does a unit award directly to the same supplier in "
                 "two or more years, relative to chance?",
        method=(f"HHI of supplier shares of contract value per unit (suppliers matched on lower-cased name "
                f"without legal-form tokens); top supplier's share of the unit's direct-award CHF (units with "
                f">= {MIN_UNIT_DIRECT} direct awards); repeat pair = (unit, supplier) with direct awards in "
                f">= 2 distinct years. Null: {SIMS} seeded shuffles (fixed random seed) keeping each "
                "unit's direct-award slots and years and redrawing the supplier of each slot from (a) all "
                "direct awards (supplier popularity) and (b) direct awards of the same department. Units "
                f"with >= {MIN_UNIT_CONTRACTS} contracts form the base-rate distribution."),
        coverage={**coverage(all_contracts), "units_ranked": len(ranked), "direct_awards": len(direct),
                  "distinct_suppliers_after_key_merge": len(label_of),
                  "contracts_with_named_supplier": len(contracts),
                  "suppliers_withheld_contracts": len(withheld),
                  "suppliers_withheld_share_of_contracts": wsum["share_of_contracts"],
                  "suppliers_withheld_chf": wsum["chf"],
                  "suppliers_withheld_share_of_chf": wsum["share_of_chf"]},
        results={
            "top_units_by_hhi_value": [{k: r[k] for k in hcols} for r in sorted(ranked, key=lambda r: -r["hhi_value"])[:TOP_N]],
            "top_units_by_top_direct_supplier_share": [{k: r[k] for k in tcols if k in r} for r in
                                                      sorted(topr, key=lambda r: -r["top_direct_supplier_share_of_direct_chf"])[:TOP_N]],
            "repeat_direct_award_pairs": {
                "observed_pairs": obs_pairs, "observed_pairs_direct_chf": rep_chf,
                "direct_award_pairs_total": len(pair_years),
                "share_of_pairs_repeating": round(obs_pairs / len(pair_years), 4),
                "null_global_popularity": null_g, "null_within_department": null_d,
                "top_by_direct_chf": rep_table,
            },
            "seed": SEED, "simulations": SIMS,
        },
        base_rate={
            "claim_refuted_or_tested": "Repeat direct awards to the same supplier reveal a privileged relationship.",
            "population": (f"{len(ranked)} units with >= {MIN_UNIT_CONTRACTS} contracts that carry a published supplier name; "
                           f"{n_units_all} units reach that number when contracts without a supplier name are counted too, "
                           "which is the base of the direct-award measure"),
            "hhi_value_quantiles": quantile_table(hh),
            "top_direct_supplier_share_quantiles": quantile_table(ts),
            "repeat_pairs_expected_under_null_global": null_g,
            "repeat_pairs_expected_under_null_department": null_d,
        },
        claims_tested=[ClaimTested(
            claim="Repeat direct awards to the same supplier reveal a privileged relationship.",
            source="hypothesis", verdict=verdict, why=why)],
        caveats=[
            "Concentration and repeat pairs are computed on named suppliers only. " + withheld_note(
                withheld_summary(all_contracts), len(all_contracts)) + " Small suppliers are therefore "
            "under-represented, and a unit whose large contracts are withheld looks less concentrated than it may be.",
            "HHI depends on how many contracts a unit has; units with few contracts have a high HHI "
            "by arithmetic. Only units with >= 20 contracts are ranked; the effective number of suppliers (1 divided by the HHI) is given.",
            "Supplier matching is by normalised name only (no company register ids); spelling variants "
            "split a supplier, so repeats and concentration are understated.",
            "Art. 21 BöB grounds (sole supplier, follow-on contracts, urgency) make repeat direct awards "
            "to one supplier lawful and expected; the data carry no exception ground.",
            "The shuffle nulls ignore that real suppliers serve specific needs of a unit; the "
            "department null is closer to that but still coarse. Observed repetition above both nulls "
            "indicates continuity, which the data cannot attribute to a cause.",
            *([f"{_n(no_year)} contracts ({_units(no_year_units)}) carry no year in the source, so they cannot count "
               "towards repeats across years; repeats of that unit are understated."] if no_year else []),
            f"Only {_words(len(years))} years are observed ({years[0]}-{years[-1]}); a long relationship that started "
            f"earlier or continues later shows as at most {_words(len(years))} yearly observations.",
            "Contracts with multi-year terms awarded once appear once; they do not count as repeats.",
        ],
        sources=SOURCES, reproducibility=REPRO)
    return m


def run() -> list[Measurement]:
    contracts = load()
    return [direct_awards(contracts), threshold_bunching(contracts), supplier_concentration(contracts)]
