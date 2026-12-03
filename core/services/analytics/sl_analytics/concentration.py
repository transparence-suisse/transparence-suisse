"""Concentration indices — real measures, not raw counts.

HHI (Herfindahl) for how concentrated parliament's mandates are across sectors, and Gini for how
unequally mandates are distributed across parliamentarians. The Gini ships with a bootstrap CI so
"mandates are concentrated" is a measurement, not an impression.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from sl_schema import NodeType

from sl_analytics.metrics import ReadableGraph, mandate_concentration
from sl_analytics.sector import sector_exposure
from sl_analytics.stats import Estimate, bootstrap_ci


def hhi(counts: Sequence[float]) -> float:
    """Herfindahl–Hirschman index of a distribution of counts → [0, 1]. 1 = one bucket holds all."""
    total = sum(counts)
    if total <= 0:
        return 0.0
    return round(sum((c / total) ** 2 for c in counts), 6)


def gini(values: Sequence[float]) -> float:
    """Gini coefficient of inequality → [0, 1]. 0 = perfectly equal."""
    xs = sorted(float(v) for v in values if v >= 0)
    n = len(xs)
    s = sum(xs)
    if n == 0 or s == 0:
        return 0.0
    weighted = sum((i + 1) * x for i, x in enumerate(xs))
    return round((2 * weighted) / (n * s) - (n + 1) / n, 6)


@dataclass
class ConcentrationReport:
    mode: str = "DERIVED"
    mandate_gini: Estimate = field(default_factory=lambda: Estimate(0, 0, 0, 0))
    sector_hhi: float = 0.0
    sector_shares: dict[str, float] = field(default_factory=dict)
    politicians: int = 0


def concentration_report(graph: ReadableGraph) -> ConcentrationReport:
    """Concentration of mandates across MPs (Gini + CI) and across sectors (HHI)."""
    mc = mandate_concentration(graph)
    politicians = [
        nid for nid, n in graph.nodes.items() if NodeType.POLITICIAN in n.labels
    ]
    # Include MPs with zero declared mandates so the Gini reflects real inequality.
    counts = [float(mc.get(pid, 0)) for pid in politicians] or [float(v) for v in mc.values()]
    mandate_gini = bootstrap_ci(counts, statistic=gini, seed=0)

    sec = sector_exposure(graph)
    totals: dict[str, int] = {}
    for exp in sec.person_exposure.values():
        for s, n in exp.items():
            totals[s] = totals.get(s, 0) + n
    grand = sum(totals.values())
    ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    shares = {s: round(v / grand, 4) for s, v in ordered} if grand else {}
    return ConcentrationReport(
        mandate_gini=mandate_gini,
        sector_hhi=hhi(list(totals.values())),
        sector_shares=shares,
        politicians=len(politicians),
    )
