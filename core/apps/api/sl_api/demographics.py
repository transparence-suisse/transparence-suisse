"""Aggregate 'who governs Switzerland' demographics, derived entirely from data already in the
graph (no extra ingestion): age, gender, party size, canton, and profession breakdowns.

Strictly descriptive counts over the sitting members — no scoring, no judgment (ADR 0002).
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from typing import Any

from sl_reconciliation import InMemoryGraphStore
from sl_schema import NodeType

from sl_api.graphutil import person_party_map
from sl_api.narrative import parse_birth_year

_AGE_BUCKETS: tuple[tuple[str, int, int], ...] = (
    ("under 40", 0, 39),
    ("40–49", 40, 49),
    ("50–59", 50, 59),
    ("60–69", 60, 69),
    ("70 +", 70, 200),
)


def _median(values: list[int]) -> int | None:
    if not values:
        return None
    s = sorted(values)
    return s[len(s) // 2]


def compute_demographics(store: InMemoryGraphStore) -> dict[str, Any]:
    year = datetime.now(UTC).year
    pmap = person_party_map(store)
    persons = [n for n in store.nodes.values() if n.type is NodeType.PERSON]

    ages: list[int] = []
    age_by_party: dict[str, list[int]] = {}
    gender_by_party: dict[str, Counter[str]] = {}
    party_counts: Counter[str] = Counter()
    canton_counts: Counter[str] = Counter()
    occ_counts: Counter[str] = Counter()
    gender_overall: Counter[str] = Counter()

    for p in persons:
        attrs = p.attributes or {}
        party = pmap.get(p.id) or "—"
        party_counts[party] += 1
        by = parse_birth_year(attrs.get("date_of_birth"))
        if by:
            age = year - by
            ages.append(age)
            age_by_party.setdefault(party, []).append(age)
        g = (attrs.get("gender") or "").lower()
        if g in ("m", "f"):
            gender_overall[g] += 1
            gender_by_party.setdefault(party, Counter())[g] += 1
        if attrs.get("canton"):
            canton_counts[attrs["canton"]] += 1
        if attrs.get("occupation"):
            occ_counts[attrs["occupation"]] += 1

    # Order parties by size so every breakdown shares one consistent ordering.
    party_order = [p for p, _ in party_counts.most_common()]

    age_hist = [
        {"range": label, "count": sum(1 for a in ages if lo <= a <= hi)}
        for label, lo, hi in _AGE_BUCKETS
    ]

    return {
        "mode": "DERIVED",
        "disclaimer": "Descriptive composition of the sitting chamber — counts only, no ranking.",
        "n_members": len(persons),
        "age": {
            "median": (year - _median([year - a for a in ages])) if ages else None,
            "median_age": _median(ages),
            "histogram": age_hist,
            "with_birth_year": len(ages),
        },
        "gender": {
            "overall": dict(gender_overall),
            "by_party": [
                {
                    "party": party,
                    "f": gender_by_party.get(party, Counter()).get("f", 0),
                    "m": gender_by_party.get(party, Counter()).get("m", 0),
                    "total": party_counts[party],
                }
                for party in party_order
            ],
        },
        "parties": [{"party": p, "count": party_counts[p]} for p in party_order],
        "party_median_age": [
            {"party": p, "median_age": _median(age_by_party.get(p, []))}
            for p in party_order
            if age_by_party.get(p)
        ],
        "cantons": [{"canton": c, "count": n} for c, n in canton_counts.most_common()],
        "professions": [{"name": o, "count": n} for o, n in occ_counts.most_common(20)],
    }
