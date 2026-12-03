"""SOGC / SHAB ingestion — dated directorship changes from the official commerce gazette.

This is the primary source for *actual* board memberships (vs. MPs' self-declarations): each
publication records appointments and resignations with a date and the company's UID. The company
side is UID-anchored (so it merges with Zefix), while the person side is free text and is therefore
routed through probabilistic resolution (the hard MP↔director match).

The live SHAB feed (amtsblattportal.ch) returns semi-structured XML/HTML whose person/function
parsing is brittle; that parser is the gated part. The mapping from a normalised ``SogcMutation``
to observations — the part that defines correctness — is fully tested here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sl_provenance import (
    DocumentRef,
    EntityObservation,
    ExtractionMethod,
    Observation,
    ObservedNode,
    base_confidence,
    get_source,
)
from sl_schema import Lang, NodeType, Predicate, ValidityPeriod

SOURCE_ID = "sogc"
_SOURCE = get_source(SOURCE_ID)
_METHOD = ExtractionMethod.RULE_BASED
_CONFIDENCE = base_confidence(_SOURCE, _METHOD)

# Function keywords → predicate (governing-body roles → board membership).
_BOARD_KEYWORDS = (
    "verwaltungsrat", "präsident", "vizepräsident", "delegierter", "geschäftsführer",
    "administrateur", "président", "directeur", "amministratore", "presidente", "direktor",
)


def _function_predicate(function: str | None) -> Predicate:
    if function and any(k in function.casefold() for k in _BOARD_KEYWORDS):
        return Predicate.BOARD_MEMBER_OF
    # Signatory/other roles default to a generic mandate rather than asserting board membership.
    return Predicate.HAS_MANDATE_IN


@dataclass(frozen=True)
class SogcPerson:
    name: str
    function: str | None = None


@dataclass(frozen=True)
class SogcMutation:
    """One normalised commerce-register publication."""

    publication_id: str
    publication_date: date
    company_name: str
    company_uid: str | None = None  # CHE-###.###.###
    url: str = ""
    appointments: list[SogcPerson] = field(default_factory=list)
    resignations: list[SogcPerson] = field(default_factory=list)
    lang: Lang = Lang.DE


def _company_node(m: SogcMutation) -> ObservedNode:
    return ObservedNode(
        type=NodeType.COMPANY,
        label=m.company_name,
        lang=m.lang,
        source_key=m.company_uid if m.company_uid else None,
        source_key_scheme="zefix/UID" if m.company_uid else None,
    )


def _doc(m: SogcMutation) -> DocumentRef:
    content = json.dumps(m.__dict__, sort_keys=True, default=str, ensure_ascii=False).encode()
    return DocumentRef.from_content(
        source_id=SOURCE_ID,
        uri=m.url or f"https://www.shab.ch/#!/search/publications/{m.publication_id}",
        content=content,
        source_record_id=m.publication_id,
    )


def map_mutation(m: SogcMutation) -> tuple[list[EntityObservation], list[Observation]]:
    """A SOGC publication → (company entity obs, directorship relationship obs).

    Appointments open a validity period at the publication date; resignations close one
    (``valid_to`` = publication date), so the bitemporal model reflects real-world tenure.
    """
    doc = _doc(m)
    company = _company_node(m)
    entities = [
        EntityObservation(
            source_id=SOURCE_ID, document=doc, node=company,
            extraction_method=_METHOD, confidence=_CONFIDENCE,
        )
    ]
    edges: list[Observation] = []
    for person, is_appointment in (
        *[(p, True) for p in m.appointments],
        *[(p, False) for p in m.resignations],
    ):
        validity = (
            ValidityPeriod(valid_from=m.publication_date)
            if is_appointment
            else ValidityPeriod(valid_to=m.publication_date)
        )
        edges.append(
            Observation(
                source_id=SOURCE_ID,
                document=doc,
                predicate=_function_predicate(person.function),
                # free-text person → no anchor → probabilistic resolution (MP↔director match)
                subject=ObservedNode(type=NodeType.PERSON, label=person.name, lang=m.lang),
                object=company,
                validity=validity,
                extraction_method=_METHOD,
                confidence=_CONFIDENCE,
                attributes={"function": person.function} if person.function else {},
            )
        )
    return entities, edges


def parse_publication(payload: dict[str, Any]) -> SogcMutation:
    """Best-effort parse of a structured SHAB publication payload into a SogcMutation.

    Tolerant to the live feed's field names; the brittle free-text HR-entry parsing is out of scope
    here (the normalised SogcMutation is the tested contract)."""
    return SogcMutation(
        publication_id=str(payload.get("id") or payload.get("publicationId") or ""),
        publication_date=date.fromisoformat(str(payload["date"])[:10]),
        company_name=payload.get("companyName") or payload.get("name") or "",
        company_uid=payload.get("uid"),
        url=payload.get("url", ""),
        appointments=[SogcPerson(**p) for p in payload.get("appointments", [])],
        resignations=[SogcPerson(**p) for p in payload.get("resignations", [])],
    )
