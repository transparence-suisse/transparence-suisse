"""Registry of the data sources we ingest, with their tier and licensing.

Source *tier* is the backbone of principled confidence: a structured pull from an official
API is trusted more than an LLM extraction from a gazette PDF. The registry is the single
place those facts live, so confidence priors stay consistent across the whole pipeline.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict
from sl_schema import Lang


class SourceTier(StrEnum):
    """Trust tier of a source, from most to least authoritative."""

    PRIMARY_OFFICIAL = "primary_official"  # official structured registries/APIs
    OFFICIAL_GAZETTE = "official_gazette"  # official but semi-structured (SOGC/SHAB)
    CURATED_SECONDARY = "curated_secondary"  # human-curated derived datasets (Lobbywatch)
    AGGREGATOR = "aggregator"  # catalogs/mirrors


class Source(BaseModel):
    """A data source. ``id`` is the stable key referenced by every observation."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    tier: SourceTier
    base_url: str
    license: str
    languages: tuple[Lang, ...] = ()
    notes: str = ""


# The authoritative registry. Mirrors docs/architecture/data-sources.md.
# https://www.parlament.ch/de/über-das-parlament/fakten-und-zahlen/open-data-web-services, "Nutzungsbedingungen"
PARLIAMENT_TERMS = (
    "Parliamentary Services terms: source «Parlamentsdienste der Bundesversammlung, Bern», content unaltered, "
    "download date shown, not presented as an official publication"
)

SOURCES: dict[str, Source] = {
    s.id: s
    for s in (
        Source(
            id="parliament_odata",
            name="Swiss Parliament OData web service",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://ws.parlament.ch/odata.svc",
            license=PARLIAMENT_TERMS,
            languages=(Lang.DE, Lang.FR, Lang.IT, Lang.EN),
            notes="PersonInterest is self-declared by MPs; absence of a tie is not evidence.",
        ),
        Source(
            id="zefix_rest",
            name="Zefix Central Business Name Index REST API",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://www.zefix.ch/ZefixPublicREST/api/v1",
            license="opendata.swiss: open use, attribution required",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Company core data + UID anchor; officers come from SOGC, not the index.",
        ),
        Source(
            id="sogc",
            name="Swiss Official Gazette of Commerce (SOGC/SHAB)",
            tier=SourceTier.OFFICIAL_GAZETTE,
            base_url="https://www.shab.ch",
            license="official publication",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Primary source for dated directorship changes; free-text person names.",
        ),
        Source(
            id="lobbywatch",
            name="Lobbywatch.ch interest-ties database",
            tier=SourceTier.CURATED_SECONDARY,
            base_url="https://lobbywatch.ch",
            license="CC BY-SA 4.0 (current data only; historised data is copyright-protected, not licensed); attribution required, ShareAlike if Lobbywatch is the main source",
            languages=(Lang.DE, Lang.FR),
            notes="Human-verified; used to cross-validate, never as sole ground truth.",
        ),
        Source(
            id="parl_access_register",
            name="Art. 69 ParlG building-pass register (parlament.ch PDF)",
            tier=SourceTier.OFFICIAL_GAZETTE,
            base_url="https://www.parlament.ch/centers/documents/de/zutrittsberechtigte-nr.pdf",
            license=PARLIAMENT_TERMS,
            languages=(Lang.DE,),
            notes="PDF overwritten in place; history rebuilt from Internet Archive. Pass holders are private individuals: never create PERSON nodes for them.",
        ),
        Source(
            id="parl_groups_register",
            name="Art. 63 ParlG register of parliamentary groups (parlament.ch PDF)",
            tier=SourceTier.OFFICIAL_GAZETTE,
            base_url="https://www.parlament.ch/centers/documents/de/gruppen-der-bundesversammlung.pdf",
            license=PARLIAMENT_TERMS,
            languages=(Lang.DE, Lang.FR),
        ),
        Source(
            id="efk_political_finance",
            name="Federal Audit Office political-finance register",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://politikfinanzierung.efk.admin.ch",
            license="official publication (Art. 76b ff. BPR)",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Natural-person donors must stay pseudonymous in every published output.",
        ),
        Source(
            id="bkb_procurement",
            name="Federal procurement contracts above CHF 50,000 (BKB annual lists)",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://opendata.swiss",
            license="opendata.swiss: open use, attribution required",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Art. 48 BoeB / Art. 27 VoeB. Central federal administration only.",
        ),
        Source(
            id="simap",
            name="simap.ch award and direct-award notices of cantons and municipalities",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://www.simap.ch",
            license="simap.ch API terms: free read access without account, reuse allowed, data unaltered, "
            "with the notice that this is not an official publication",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Public API /api/publications. Only notices above the cantonal publication thresholds; "
            "platform relaunched 2024-07-01. Natural-person suppliers are not stored.",
        ),
        Source(
            id="fedlex",
            name="Fedlex (consultations, Federal Council messages, consolidated law)",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://fedlex.data.admin.ch/sparqlendpoint",
            license="opendata.swiss: open use",
            languages=(Lang.DE, Lang.FR, Lang.IT),
        ),
        Source(
            id="federal_archives_consultations",
            name="Federal Archives consultations metadata 1960-1991",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://opendata.swiss",
            license="opendata.swiss: open use",
            languages=(Lang.DE, Lang.FR),
        ),
        Source(
            id="cantonal_interest_registers",
            name="Cantonal parliament interest registers (BS, BL, BE open data)",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://data.bs.ch",
            license="cantonal OGD: open use, attribution required",
            languages=(Lang.DE,),
            notes="Only 3 of 26 cantons publish machine-readable registers.",
        ),
        Source(
            id="internet_archive",
            name="Internet Archive Wayback captures of official documents",
            tier=SourceTier.AGGREGATOR,
            base_url="https://web.archive.org",
            license="archived copies of official publications",
            languages=(),
        ),
        Source(
            id="wikidata",
            name="Wikidata",
            tier=SourceTier.CURATED_SECONDARY,
            base_url="https://query.wikidata.org/sparql",
            license="CC0",
            languages=(),
        ),
        Source(
            id="uid_register",
            name="BFS UID register, public web service (UID-WSE)",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://www.uid-wse.admin.ch/V5.0/PublicServices.svc",
            license="free public service; rate-limited (20 requests per minute)",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Covers associations and foundations that are not in the commercial "
            "register. Second oracle for organisation links.",
        ),
        Source(
            id="soe_registry",
            name="Curated list of state-owned enterprises (federal and cantonal holdings)",
            tier=SourceTier.CURATED_SECONDARY,
            base_url="https://www.efv.admin.ch",
            license="derived from official participation reports; every row cites its source",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Each entry names its owner, ownership share and the official document "
            "that states it. Built in measures/st_measures/data/soe_registry.json.",
        ),
        Source(
            id="efv_subsidies",
            name="Federal Finance Administration: federal subsidies (Staatsrechnung, subsidy reports)",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://www.efv.admin.ch",
            license="opendata.swiss / admin.ch: open use, attribution required",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Subsidies by credit and recipient category; payments to natural persons "
            "(e.g. direct payments to farms) are never ingested at recipient level.",
        ),
        Source(
            id="curia_vista",
            name="Curia Vista parliamentary business (via the Parliament OData service)",
            tier=SourceTier.PRIMARY_OFFICIAL,
            base_url="https://ws.parlament.ch/odata.svc/Business",
            license="opendata.swiss: open use, attribution required",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Motions, postulates, initiatives and their votes; used to list earlier "
            "reform attempts per register gap.",
        ),
        Source(
            id="intercantonal_conferences",
            name="Websites of the intercantonal conferences (KdK and directors' conferences) and their published statutes, reports and principles",
            tier=SourceTier.CURATED_SECONDARY,
            base_url="https://kdk.ch",
            license="public web pages; each field cites its URL and check date",
            languages=(Lang.DE, Lang.FR, Lang.IT),
            notes="Self-published by each conference; absence on the pages searched is not proof "
            "that a document does not exist.",
        ),
        Source(
            id="opendata_swiss",
            name="opendata.swiss central catalog",
            tier=SourceTier.AGGREGATOR,
            base_url="https://opendata.swiss",
            license="varies per dataset; mostly open use, attribution required",
            languages=(Lang.DE, Lang.FR, Lang.IT, Lang.EN),
        ),
    )
}


def get_source(source_id: str) -> Source:
    try:
        return SOURCES[source_id]
    except KeyError as exc:
        raise KeyError(f"Unknown source id {source_id!r}; register it in sources.py") from exc
