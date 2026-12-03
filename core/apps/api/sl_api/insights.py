"""Aggregate insight bundle for the dashboard, heatmap, and interlock views.

Computed once at graph-build time and cached on GraphState, so the data-heavy views (committee×
sector matrix, null-model significance) are served instantly. Everything here is DERIVED and
descriptive; the significance figure is included precisely so the UI can caveat raw interlock
counts rather than sensationalise them.
"""

from __future__ import annotations

from typing import Any

from sl_analytics import (
    AnalyticsReport,
    concentration_report,
    coverage_report,
    interlock_significance,
    sector_exposure,
)
from sl_reconciliation import InMemoryGraphStore

from sl_api.graphutil import node_name as _name
from sl_api.graphutil import person_party_map as _person_party


def build_insights(store: InMemoryGraphStore, analytics: AnalyticsReport) -> dict[str, Any]:
    # Sector exposure: per-person → totals, committee matrix, party matrix.
    sec = sector_exposure(store)
    sector_totals: dict[str, int] = {}
    for exp in sec.person_exposure.values():
        for s, n in exp.items():
            sector_totals[s] = sector_totals.get(s, 0) + n
    columns = [s for s, _ in sorted(sector_totals.items(), key=lambda kv: kv[1], reverse=True)]

    committees = sorted(
        (
            {
                "id": str(cid),
                "name": _name(store, cid),
                "sectors": secs,
                "total": sum(secs.values()),
            }
            for cid, secs in sec.committee_sectors.items()
        ),
        key=lambda c: c["total"],
        reverse=True,
    )[:16]

    person_party = _person_party(store)
    party_sectors: dict[str, dict[str, int]] = {}
    for pid, exp in sec.person_exposure.items():
        party = person_party.get(pid)
        if not party:
            continue
        bucket = party_sectors.setdefault(party, {})
        for s, n in exp.items():
            bucket[s] = bucket.get(s, 0) + n
    parties = sorted(
        ({"party": p, "sectors": s, "total": sum(s.values())} for p, s in party_sectors.items()),
        key=lambda x: x["total"],
        reverse=True,
    )[:12]

    # Interlock significance (honest baseline); no named person pairs are listed.
    sig = interlock_significance(store, iterations=60, seed=0)

    conc = concentration_report(store)
    cov = coverage_report(store)

    return {
        "mode": "DERIVED",
        "disclaimer": "Structural descriptors only — not indicators of wrongdoing or intent.",
        "coverage": cov.as_dict(),
        "concentration": {
            "mandate_gini": conc.mandate_gini.as_dict(),
            "sector_hhi": conc.sector_hhi,
            "sector_shares": conc.sector_shares,
        },
        "sectors": {
            "columns": columns,
            "totals": sector_totals,
            "classified": sec.classified,
            "unknown": sec.unknown,
            "committees": committees,
            "parties": parties,
        },
        "interlocks": {
            "significance": sig.as_dict(),
        },
    }
