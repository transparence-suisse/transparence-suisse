"""Coverage metrics — so every structural number ships with how complete its inputs are.

A concentration or centrality figure means little without knowing what fraction of organisations
were resolved to a registry id, or sector-classified. Surfacing coverage is what keeps the tool
honest about gaps (e.g. self-declaration incompleteness, unclassified orgs) rather than implying
the picture is exhaustive.
"""

from __future__ import annotations

from dataclasses import dataclass

from sl_schema import MANDATE_PREDICATES, ORG_TYPES, NodeType

from sl_analytics.metrics import ReadableGraph
from sl_analytics.sector import classify_sector


def _pct(num: int, den: int) -> float:
    return round(num / den, 4) if den else 0.0


@dataclass
class CoverageReport:
    mode: str = "DERIVED"
    orgs_total: int = 0
    orgs_uid_anchored: int = 0
    orgs_sector_classified: int = 0
    org_uid_coverage: float = 0.0
    org_sector_coverage: float = 0.0
    persons_total: int = 0
    persons_anchored: int = 0
    person_anchor_coverage: float = 0.0
    mandates_total: int = 0
    mandates_sector_classified: int = 0
    mandate_sector_coverage: float = 0.0

    def as_dict(self) -> dict[str, float | int]:
        return {
            "orgs_total": self.orgs_total,
            "org_uid_coverage": self.org_uid_coverage,
            "org_sector_coverage": self.org_sector_coverage,
            "person_anchor_coverage": self.person_anchor_coverage,
            "mandate_sector_coverage": self.mandate_sector_coverage,
        }


def coverage_report(graph: ReadableGraph) -> CoverageReport:
    r = CoverageReport()
    sector_of: dict[object, bool] = {}
    for nid, n in graph.nodes.items():
        if n.type in ORG_TYPES:
            r.orgs_total += 1
            if n.anchor_scheme == "zefix/UID":
                r.orgs_uid_anchored += 1
            classified = classify_sector(n.canonical_name.preferred() or "") is not None
            sector_of[nid] = classified
            if classified:
                r.orgs_sector_classified += 1
        elif n.type is NodeType.PERSON:
            r.persons_total += 1
            if n.anchor_scheme:
                r.persons_anchored += 1

    for e in graph.edges.values():
        if e.predicate in MANDATE_PREDICATES and e.object_id in sector_of:
            r.mandates_total += 1
            if sector_of[e.object_id]:
                r.mandates_sector_classified += 1

    r.org_uid_coverage = _pct(r.orgs_uid_anchored, r.orgs_total)
    r.org_sector_coverage = _pct(r.orgs_sector_classified, r.orgs_total)
    r.person_anchor_coverage = _pct(r.persons_anchored, r.persons_total)
    r.mandate_sector_coverage = _pct(r.mandates_sector_classified, r.mandates_total)
    return r
