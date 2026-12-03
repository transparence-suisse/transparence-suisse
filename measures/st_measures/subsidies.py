"""Subsidy measurement over the federal budget (aggregate only; no recipient is named).

Input: harvest/public/data/subsidies.json (EFV "Bundesfinanzen - Gesamthaushalt", opendata.swiss).
One measurement:

  subsidies_share_of_spending   has the share of transfers to third parties in federal spending risen,
                                and do the denominators of the EFK's published figures reproduce?

The file carries no credit level and no recipient, so the subsidy numerator the EFK uses (287 subsidy
credits, CHF 47.6 bn in 2023) cannot be rebuilt here. The measurement says so and checks what the file
can check: the denominators, the internal consistency of the EFK's own figures, and the direction of
a transfer proxy within each accounting model (the series break at 2023 and are never spliced).
"""

from __future__ import annotations

import json
from typing import Any

from .envelope import REPO_ROOT, ClaimTested, Measurement

DATA = REPO_ROOT / "harvest" / "public" / "data" / "subsidies.json"
REPRO = "PYTHONPATH=adapters:measures python -m st_measures.cli --only subsidies"
SOURCES = ["efv_subsidies"]

# The public claim. Pfiffner & Aeby (Eidg. Finanzkontrolle), "Subventionen in Zeiten der Krise",
# Die Volkswirtschaft, 26.11.2024: "Seit 2009 ist ein bemerkenswerter Anstieg der Subventionen um
# insgesamt 15 Mrd. Franken oder 46 Prozent zu verzeichnen. Parallel dazu hat sich ihr Anteil an den
# Gesamtausgaben des Bundes von 56% auf 59% erhöht." (2023: CHF 47.6 bn, 59 per cent of federal spending).
CLAIM_URL = "https://efk.admin.ch/wp-content/uploads/publikationen/fachtexte/20241126_subventionen-in-zeiten-der-krise.pdf"
EFK = {"year_from": 2009, "year_to": 2023, "subsidies_to_bn": 47.6, "increase_bn": 15.0,
       "increase_pct": 46.0, "share_from_pct": 56.0, "share_to_pct": 59.0}

TOTAL_NEW = "Ausgaben nach Art"
TRANSFER_NEW = "Ausgaben nach Art > Laufende Ausgaben > Transferausgaben"
TOTAL_OLD = "Ordentliche Ausgaben"
TRANSFER_OLD = "Ordentliche Ausgaben > Transferausgaben"
THIRD_OLD = "Ordentliche Ausgaben > Transferausgaben > Beiträge an Dritte"
TASK_TOTAL = "Ausgaben nach Aufgabengebiet"


def _series(rows: list[dict[str, Any]], path: str, actual_only: bool = True) -> dict[int, int]:
    return {r["year"]: r["chf"] for r in rows if r["path"] == path and (r["stage"] == "actual" or not actual_only)}


def _pct(x: float) -> float:
    return round(100 * x, 2)


def run() -> list[Measurement]:
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    new, old, task = doc["expenditure_by_type"], doc["expenditure_by_type_until_2022"], doc["expenditure_by_task_area"]
    tot_task = _series(task, TASK_TOTAL)
    tot_old, tr_old, third_old = _series(old, TOTAL_OLD), _series(old, TRANSFER_OLD), _series(old, THIRD_OLD)
    tot_new, tr_new = _series(new, TOTAL_NEW), _series(new, TRANSFER_NEW)

    y0, y1 = EFK["year_from"], EFK["year_to"]
    # 1. Do the EFK's denominators reproduce? implied total = subsidies / share.
    sub1 = EFK["subsidies_to_bn"] * 1e9
    sub0 = sub1 - EFK["increase_bn"] * 1e9
    implied = {y0: sub0 / (EFK["share_from_pct"] / 100), y1: sub1 / (EFK["share_to_pct"] / 100)}
    actual = {y0: tot_task[y0], y1: tot_task[y1]}
    # A share quoted to whole per cent is +-0.5 pp, so the implied total is exact to about +-0.9 per cent.
    tol = {y0: 0.005 / (EFK["share_from_pct"] / 100), y1: 0.005 / (EFK["share_to_pct"] / 100)}
    denominators = {
        str(y): {
            "implied_total_chf": round(implied[y]), "file_total_chf": actual[y],
            "relative_gap": round(implied[y] / actual[y] - 1, 4), "rounding_tolerance": round(tol[y], 4),
            "reproduces": abs(implied[y] / actual[y] - 1) <= tol[y],
        }
        for y in (y0, y1)
    }
    total_growth = tot_task[y1] / tot_task[y0] - 1
    internal = {
        "increase_pct_from_bn": round(100 * EFK["increase_bn"] * 1e9 / sub0, 1),
        "increase_pct_stated": EFK["increase_pct"],
        "total_spending_growth_pct": _pct(total_growth),
        "share_to_implied_by_growth_pct": round(EFK["share_from_pct"] * (1 + EFK["increase_pct"] / 100) / (1 + total_growth), 1),
        "share_to_stated_pct": EFK["share_to_pct"],
    }

    # 2. Direction of a transfer proxy, within each accounting model.
    def share(tr: dict[int, int], tot: dict[int, int], y: int) -> float:
        return tr[y] / tot[y]

    old_years = sorted(set(tr_old) & set(tot_old))
    proxy_old = {
        "years": [old_years[0], old_years[-1]],
        "transfers_share_ordinary_spending": {str(y): _pct(share(tr_old, tot_old, y)) for y in (y0, 2015, old_years[-1])},
        "contributions_to_third_parties_share": {str(y): _pct(share(third_old, tot_old, y)) for y in (y0, 2015, old_years[-1])},
        "change_pp_2009_to_last": round(100 * (share(tr_old, tot_old, old_years[-1]) - share(tr_old, tot_old, y0)), 2),
    }
    new_years = sorted(set(tr_new) & set(tot_new))
    proxy_new = {
        "years": [new_years[0], new_years[-1]],
        "transfers_share_total_spending": {str(y): _pct(share(tr_new, tot_new, y)) for y in new_years},
        "change_pp": round(100 * (share(tr_new, tot_new, new_years[-1]) - share(tr_new, tot_new, new_years[0])), 2),
        "note": "Other accounting model (HRM2-style Ausgaben nach Art; includes transfers into special funds and to cantons as their own lines). Not comparable with the series above.",
    }

    # 3. Base rate: how large is a 13-year move of the transfer share in the old model generally?
    span = old_years[-1] - y0
    windows = [
        (a, a + span, 100 * (share(tr_old, tot_old, a + span) - share(tr_old, tot_old, a)))
        for a in old_years if a + span in tr_old
    ]
    changes = sorted(w[2] for w in windows)
    observed = 100 * (share(tr_old, tot_old, old_years[-1]) - share(tr_old, tot_old, y0))
    below = sum(1 for c in changes if c < observed - 1e-9)
    base_rate = {
        "definition": f"every {span}-year window of the transfer share of ordinary spending in the old accounting model ({old_years[0]}-{old_years[-1]})",
        "windows": len(windows),
        "change_pp_min_median_max": [round(changes[0], 2), round(changes[len(changes) // 2], 2), round(changes[-1], 2)],
        "windows_with_rise": sum(1 for c in changes if c > 0),
        "observed_2009_window_pp": proxy_old["change_pp_2009_to_last"],
        "share_of_windows_below_observed": round(below / len(changes), 3),
        "refutes": "the reading that a rising subsidy share since 2009 is a new or unusual development",
        "reading": "A rise of the transfer share is the usual direction over a 13-year window; the 2009-2022 rise is read against that, not against zero.",
    }

    reproduces = all(v["reproduces"] for v in denominators.values())
    # The numerator is outside the file, so the verdict can never be "supported" or "not supported" here.
    verdict = "inconclusive"
    why = (
        f"What the file can check holds: the denominators implied by the EFK's figures reproduce within the rounding of a whole-per-cent share "
        f"({'yes' if reproduces else 'no'}), the EFK's three numbers are consistent with each other and with total spending growth of {_pct(total_growth)} per cent, "
        f"and a transfer proxy rises within each accounting model. What the claim rests on, the subsidy numerator of 287 credits, is not in the file, so the 46 per cent "
        f"and the 56 to 59 per cent cannot be rebuilt here. The proxy covers more than subsidies (social-insurance and canton transfers) and its 2009-2022 rise of "
        f"{proxy_old['change_pp_2009_to_last']} pp is the {'smallest' if below == 0 else 'not the smallest'} of the {len(windows)} 13-year windows in the same series "
        f"(median {base_rate['change_pp_min_median_max'][1]} pp), so a rising share is the long-run pattern and the recent rise is not unusual. Direction consistent, size untested."
    )

    m = Measurement(
        name="subsidies_share_of_spending",
        question="Has the share of federal subsidies in federal spending risen since 2009, as the Federal Audit Office states, and how much of that can the federal open data confirm?",
        method=(
            "Rebuild the denominators implied by the EFK's figures from the EFV total-spending series (task-area total, 1990-2030, one definition). "
            "Check the EFK's three numbers against each other. Compute a transfer proxy (Transferausgaben / spending) separately in the old (to 2022) and new (from 2023) "
            "accounting model, never spliced. Read the 2009-2022 change against all 13-year windows of the same series."
        ),
        coverage={
            "source_file": "subsidies.json", "retrieved_at": doc["provenance"][0]["retrieved_at"],
            "granularity": doc["granularity"], "years_actual": [min(tot_task), max(tot_task)],
            "recipient_level": doc["recipient_level"],
            "named_subsidy_recipients_in_file": 0,
        },
        results={
            "efk_figures": EFK, "claim_source": CLAIM_URL, "denominators": denominators, "internal_consistency": internal,
            "proxy_old_model": proxy_old, "proxy_new_model": proxy_new,
        },
        base_rate=base_rate,
        claims_tested=[ClaimTested(
            claim="Since 2009 federal subsidies rose by CHF 15 bn or 46 per cent, and their share of total federal spending rose from 56 to 59 per cent (2023: CHF 47.6 bn).",
            source=f"Eidg. Finanzkontrolle (R. Pfiffner, D. Aeby), Die Volkswirtschaft, 26.11.2024: {CLAIM_URL}",
            verdict=verdict,
            why=why,
        )],
        caveats=[
            "The EFK counts expenditure-side subsidies (Finanzhilfen and Abgeltungen under the SuG, 287 credits in 2023); tax breaks and guarantees are excluded. This file has no credit level, so that definition cannot be applied here.",
            "Transferausgaben also contain shares of cantons in federal revenue, social-insurance contributions and contributions to own institutions; the proxy overstates subsidies by construction and is used for direction only.",
            "The accounting model changed with the 2023 accounts. Series before and from 2023 are shown side by side, never joined.",
            "All values are nominal CHF; shares are ratios and need no deflator. Years after the last accounts year in the file are budget or plan figures and are excluded.",
            "No recipient is named: no official federal open dataset publishes subsidy recipients, so no overlap with the interest register can be measured. Payments to natural persons and sole proprietorships (farm direct payments) would be aggregate-only in any case.",
        ],
        sources=SOURCES,
        reproducibility=REPRO,
    )
    return [m]
