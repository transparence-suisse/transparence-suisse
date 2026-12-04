"""Reference values for the Gemeinde-Kit (kit/vergleichswerte.md), computed from published record files only.

Inputs (all in the release bundle): harvest/public/data/procurement.json, person_interest.json and
cantonal_interests.json. Two measurements:

  kit_consultancy_contracts       how common are consultancy contracts in the federal administration,
                                  and in how many awarding units?
  kit_declarations_per_member     how many interest ties does a member of the Federal Assembly or of the
                                  three cantonal parliaments with open registers declare?

Both are aggregates. No organisation, supplier or person is named or listed; counts per member are only
summarised (mean, median, share of members at or above a count), never shown per member.
"""

from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from typing import Any

from .envelope import REPO_ROOT, ClaimTested, Measurement

DATA = REPO_ROOT / "harvest" / "public" / "data"
REPRO = "PYTHONPATH=adapters:measures python -m st_measures.cli --only kit_reference"

# Same definition as the procurement producer (harvest/scripts/build_procurement_findings.mjs, CONSULTANCY).
CONSULTANCY = re.compile(
    r"beratung|unterst(ü|u)tzung|studie|gutachten|expertise|kommunikation|(ö|o)ffentlichkeitsarbeit", re.I)
MIN_UNIT_CONTRACTS = 20  # same threshold as the procurement measures


def _load(name: str) -> Any:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def consultancy(contracts: list[dict[str, Any]]) -> dict[str, Any]:
    cons = [c for c in contracts if CONSULTANCY.search(c.get("object") or "")]
    total_chf = sum(c["value_chf"] for c in contracts)
    cons_chf = sum(c["value_chf"] for c in cons)
    units = Counter(c["unit"] for c in contracts)
    with_cons = {c["unit"] for c in cons}
    larger = [u for u, n in units.items() if n >= MIN_UNIT_CONTRACTS]
    return {
        "contracts": len(contracts), "total_chf": total_chf,
        "consultancy_contracts": len(cons), "consultancy_chf": cons_chf,
        "consultancy_share_of_contracts": round(len(cons) / len(contracts), 4),
        "consultancy_share_of_chf": round(cons_chf / total_chf, 4),
        "contracts_without_object_label": sum(1 for c in contracts if not c.get("object")),
        "units": len(units), "units_with_consultancy": len(with_cons),
        "units_with_at_least_20_contracts": len(larger),
        "of_those_with_consultancy": sum(1 for u in larger if u in with_cons),
    }


def per_member(counts: Counter) -> dict[str, Any]:
    v = sorted(counts.values())
    n = len(v)
    return {
        "declarations": sum(v), "members": n,
        "declarations_per_member": round(sum(v) / n, 1),
        "median_per_member": statistics.median(v),
        "share_of_members_with_at_least_2": round(sum(x >= 2 for x in v) / n, 3),
        "share_of_members_with_at_least_5": round(sum(x >= 5 for x in v) / n, 3),
    }


def declarations(federal: list[dict[str, Any]], cantonal: list[dict[str, Any]]) -> dict[str, Any]:
    fed = per_member(Counter(r["person_number"] for r in federal))
    per_canton = {}
    for canton in sorted({r["canton"] for r in cantonal}):
        rows = [r for r in cantonal if r["canton"] == canton]
        per_canton[canton] = {"parliament": rows[0]["parliament"], **per_member(Counter(r["member"] for r in rows))}
    return {"federal": fed, "per_canton": per_canton}


def run() -> list[Measurement]:
    proc = _load("procurement.json")
    c = consultancy(proc["contracts"])
    years = sorted({x["year"] for x in proc["contracts"] if x.get("year")})
    m1 = Measurement(
        name="kit_consultancy_contracts",
        question="How common are consultancy contracts in the central federal administration, and how many awarding units award any?",
        method=(
            "Count the published contracts whose procurement-object label matches the consultancy pattern of the procurement "
            "producer (Beratung, Unterstützung, Studie, Gutachten, Expertise, Kommunikation, Öffentlichkeitsarbeit), their value, "
            "and the awarding units with at least one such contract, among all units and among units with at least "
            f"{MIN_UNIT_CONTRACTS} contracts."
        ),
        coverage={"source_file": "procurement.json", "years": years, "contracts": c["contracts"],
                  "legal_basis": "Art. 48 BöB / Art. 27 VöB: central federal administration, contracts above CHF 50’000"},
        results=c,
        base_rate={
            "definition": "awarding units of the central federal administration with at least one consultancy contract",
            "units_with_consultancy": c["units_with_consultancy"], "units": c["units"],
            "refutes": "the reading that a public body stands out merely because it awards consultancy contracts",
        },
        claims_tested=[ClaimTested(
            claim="A public body that awards consultancy contracts stands out for that alone.",
            source="hypothesis (Gemeinde-Kit, kit/vergleichswerte.md section 2)",
            verdict="not supported",
            why=(
                f"{c['units_with_consultancy']} of {c['units']} awarding units ({c['of_those_with_consultancy']} of the "
                f"{c['units_with_at_least_20_contracts']} with at least {MIN_UNIT_CONTRACTS} contracts) awarded at least one consultancy "
                f"contract, and such contracts are {round(100 * c['consultancy_share_of_contracts'], 1)} per cent of all published contracts. "
                "Awarding them is the norm, so their presence alone does not set a body apart; what a contract was for and how it was "
                "awarded has to be read in the documents."
            ),
        )],
        caveats=[
            "The consultancy category is read from the procurement-object label, which is coarse: it groups strategy advice with IT support and translation.",
            "Only the central federal administration and only contracts above the publication threshold of CHF 50’000; cantonal and municipal contracts are not covered.",
            f"{c['contracts_without_object_label']} contracts have no object label and cannot be classified.",
        ],
        sources=["bkb_procurement"],
        reproducibility=REPRO,
    )

    d = declarations(_load("person_interest.json"), _load("cantonal_interests.json")["declarations"])
    f = d["federal"]
    medians = [x["median_per_member"] for x in d["per_canton"].values()]
    m2 = Measurement(
        name="kit_declarations_per_member",
        question="How many interest ties does a member of the Federal Assembly, and of the three cantonal parliaments that publish their register as open data, declare?",
        method=(
            "Count declarations per member in the official federal register of interests and in the open cantonal registers "
            "(Basel-Landschaft, Bern, Basel-Stadt), over members with at least one declaration. Report the mean, the median and the "
            "share of members with at least two and at least five declarations. Counts per member are summarised, never listed."
        ),
        coverage={"source_files": ["person_interest.json", "cantonal_interests.json"],
                  "cantons_with_open_register": len(d["per_canton"]), "of_cantons": 26},
        results=d,
        base_rate={
            "definition": "distribution of declared interest ties over members with at least one declaration",
            "federal_median_per_member": f["median_per_member"],
            "federal_share_with_at_least_2": f["share_of_members_with_at_least_2"],
            "refutes": "the reading that a member stands out merely because they declare several interest ties",
        },
        claims_tested=[ClaimTested(
            claim="A member of parliament who declares several interest ties stands out for that alone.",
            source="hypothesis (Gemeinde-Kit, kit/vergleichswerte.md section 3)",
            verdict="not supported",
            why=(
                f"In the Federal Assembly the median member with declarations declares {f['median_per_member']} ties and "
                f"{round(100 * f['share_of_members_with_at_least_2'], 1)} per cent declare at least two; in the three cantonal parliaments "
                f"the median is between {min(medians)} and {max(medians)}. "
                "Several declared ties are the usual case, so their number alone sets no member apart. A declaration is what the "
                "register asks for; the registers ask different things, so the levels differ partly by form."
            ),
        )],
        caveats=[
            "Members without any declaration are not in the registers' rows and are not counted; the figures describe members with at least one declaration.",
            "The three cantonal registers ask for different things (category and function, kind and dates, kind and role), so their values are not strictly comparable with each other or with the federal register.",
            "Three of 26 cantons publish a machine-readable register, probably the more transparent ones.",
            "Cantonal members are identified by the name in the register; two members with the same name in one parliament would be counted as one.",
        ],
        sources=["parliament_odata", "cantonal_interest_registers"],
        reproducibility=REPRO,
        ethics=(
            "Aggregate over members; no member is named, scored, ranked or listed. Only the mean, the median and shares of members are published."
        ),
    )
    return [m1, m2]
