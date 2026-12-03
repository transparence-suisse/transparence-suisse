"""Industry-sector classification + sector-exposure analytics.

Assigning a sector is an *inference* (keyword rules over the organisation name), so results are
labelled accordingly and unknowns stay unknown rather than being forced into a bucket. This
unlocks the spec's sector-exposure indices and committee–industry overlap, computed descriptively.

Keyword rules are multilingual (DE/FR/IT). NOGA codes from Zefix would supersede this when
available; the classifier is the no-registry-needed baseline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID

from sl_schema import MANDATE_PREDICATES, ORG_TYPES, NodeType, Predicate

from sl_analytics.metrics import ReadableGraph

CLASSIFIER_VERSION = "keyword-sector-v1"


class Sector(StrEnum):
    FINANCE = "finance"
    INSURANCE = "insurance"
    HEALTH = "health"
    PHARMA = "pharma"
    ENERGY = "energy"
    CONSTRUCTION = "construction"
    AGRICULTURE = "agriculture"
    TRANSPORT = "transport"
    EDUCATION = "education"
    MEDIA = "media"
    LABOUR = "labour_union"
    BUSINESS_ASSOCIATION = "business_association"
    PUBLIC_SECTOR = "public_sector"
    TECHNOLOGY = "technology"
    REAL_ESTATE = "real_estate"
    TOURISM = "tourism"


# Ordered: earlier, more specific rules win. Keywords avoid greedy stems (e.g. not bare "bau",
# which would swallow "Bauernverband").
_RULES: tuple[tuple[Sector, tuple[str, ...]], ...] = (
    (Sector.INSURANCE, ("versicherung", "assurance", "assicurazion", "krankenkasse", "mutuel",
                        "assekuranz", "suva", "rückversicher", "vorsorgeeinrichtung")),
    (Sector.FINANCE, ("bank", "banque", "banca", "finanz", "vorsorge", "pensionskasse",
                      "treuhand", "vermögensverwalt", "anlage", "kapital", "börse", "fintech")),
    (Sector.PHARMA, ("pharma", "biotech", "medical", "arznei", "impf", "life science",
                     "medizintechnik", "medtech", "diagnost")),
    (Sector.HEALTH, ("gesundheit", "santé", "salute", "spital", "hôpital", "klinik", "spitex",
                     "pflege", "ärzt", "médecin", "patient", "paraplegiker", "rega", "spitäler")),
    (Sector.ENERGY, ("energie", "énergie", "energia", "strom", "elektri", "solar", "wasserkraft",
                     "kernkraft", "atom", "nuklear", "windkraft", "wasserstoff", "stromnetz",
                     "erdgas", "petrol")),
    (Sector.AGRICULTURE, ("bauer", "bäuer", "landwirt", "agric", "paysan", "agrar", "weinbau",
                          "milch", "fleisch", "wald", "forst", "vieh", "winzer", "obst")),
    (Sector.CONSTRUCTION, ("bauunternehm", "baugewerbe", "baumeister", "construction", "hochbau",
                           "tiefbau", "architekt", "holzbau", "bauenschweiz", "bauwirtschaft")),
    (Sector.REAL_ESTATE, ("immobil", "real estate", "hauseigentümer", "mieter", "wohnen",
                          "wohnbau", "liegenschaft")),
    (Sector.TRANSPORT, ("verkehr", "transport", "mobilität", "mobilité", "sbb", "bahn", "auto",
                        "strasse", "logistik", "luftfahrt", "aviatik", "schifffahrt", "seilbahn")),
    (Sector.EDUCATION, ("schule", "école", "scuola", "bildung", "lehrer", "universit",
                        "fachhochschule", "berufsbildung", "hochschule", "forschung")),
    (Sector.MEDIA, ("medien", "média", "presse", "verlag", "rundfunk", "radio", "journalis",
                    "fernsehen", "zeitung")),
    (Sector.LABOUR, ("gewerkschaft", "syndicat", "sindacato", "arbeitnehmer", "unia", "travail",
                     "vpod", "angestellt", "personalverband")),
    (Sector.TECHNOLOGY, ("digital", "informatik", "software", "innovation", "ict", "telekom",
                         "glasfaser", "kommunikationsnetz", "internet", "cyber", "5g")),
    (Sector.TOURISM, ("tourismus", "tourisme", "turismo", "hotel", "gastro", "gastgewerbe",
                      "hotellerie", "bergbahn")),
    (Sector.PUBLIC_SECTOR, ("gemeinde", "kanton", "commune", "öffentlich", "städt", "behörde")),
    (Sector.BUSINESS_ASSOCIATION, ("gewerbe", "wirtschaft", "economie", "économie", "handel",
                                   "industrie", "arbeitgeber", "verband", "branchen", "kmu",
                                   "kammer", "patronal")),
)


def classify_sector(org_name: str) -> Sector | None:
    """Best-effort sector from the org name. Returns None when no rule matches (honest unknown)."""
    low = org_name.casefold()
    for sector, keywords in _RULES:
        if any(k in low for k in keywords):
            return sector
    return None


@dataclass
class SectorReport:
    mode: str = "DERIVED"
    classifier: str = CLASSIFIER_VERSION
    org_sector: dict[UUID, str] = field(default_factory=dict)
    classified: int = 0
    unknown: int = 0
    person_exposure: dict[UUID, dict[str, int]] = field(default_factory=dict)
    committee_sectors: dict[UUID, dict[str, int]] = field(default_factory=dict)


def sector_exposure(graph: ReadableGraph) -> SectorReport:
    """Classify org nodes and aggregate sector exposure per person and per committee."""
    report = SectorReport()
    for nid, node in graph.nodes.items():
        if node.type in ORG_TYPES:
            sec = classify_sector(node.canonical_name.preferred() or "")
            if sec is not None:
                report.org_sector[nid] = sec.value
                report.classified += 1
            else:
                report.unknown += 1

    # Person → sector exposure via mandate edges to classified orgs.
    for e in graph.edges.values():
        if e.predicate not in MANDATE_PREDICATES:
            continue
        subj, obj = graph.nodes.get(e.subject_id), graph.nodes.get(e.object_id)
        if not subj or not obj or subj.type is not NodeType.PERSON:
            continue
        sec = report.org_sector.get(e.object_id)
        if sec:
            exposure = report.person_exposure.setdefault(e.subject_id, {})
            exposure[sec] = exposure.get(sec, 0) + 1

    # Committee → aggregated sector exposure of its members (committee–industry overlap).
    committee_members: dict[UUID, list[UUID]] = {}
    for e in graph.edges.values():
        if e.predicate is Predicate.SITS_ON_COMMITTEE:
            committee_members.setdefault(e.object_id, []).append(e.subject_id)
    for cid, members in committee_members.items():
        acc: dict[str, int] = {}
        for pid in members:
            for sec, n in report.person_exposure.get(pid, {}).items():
                acc[sec] = acc.get(sec, 0) + n
        if acc:
            report.committee_sectors[cid] = acc
    return report
