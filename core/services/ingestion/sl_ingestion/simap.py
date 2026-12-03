"""simap.ch public-procurement ingestion — awarded contracts as graph edges.

Lets the tool answer "do procurement contracts cluster around specific institutional networks?":
each award links an awarding AGENCY to a supplier (COMPANY) via a PROCUREMENT_CONTRACT. Suppliers
are UID-anchored when available, so procurement ties merge with the same companies that appear in
board/interest networks.

The normalised ``SimapAward`` → observations mapping is the tested contract; parsing the live simap
/ opendata.swiss feeds into SimapAward is the gated part (feeds vary by gov level).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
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

SOURCE_ID = "simap"
_SOURCE = get_source(SOURCE_ID)
_METHOD = ExtractionMethod.API_STRUCTURED
_CONFIDENCE = base_confidence(_SOURCE, _METHOD)


@dataclass(frozen=True)
class SimapAward:
    publication_id: str
    award_date: date
    contract_title: str
    agency_name: str
    supplier_name: str
    supplier_uid: str | None = None  # CHE-###.###.###
    agency_uid: str | None = None
    amount: float | None = None
    url: str = ""
    lang: Lang = Lang.DE


def _doc(a: SimapAward) -> DocumentRef:
    content = json.dumps(a.__dict__, sort_keys=True, default=str, ensure_ascii=False).encode()
    return DocumentRef.from_content(
        source_id=SOURCE_ID,
        uri=a.url or f"https://www.simap.ch/#/publication/{a.publication_id}",
        content=content,
        source_record_id=a.publication_id,
    )


def map_award(a: SimapAward) -> tuple[list[EntityObservation], list[Observation]]:
    """A simap award → (agency/contract/supplier entities, RECEIVED_CONTRACT + agency edges)."""
    doc = _doc(a)
    validity = ValidityPeriod(valid_from=a.award_date)

    contract = ObservedNode(
        type=NodeType.PROCUREMENT_CONTRACT,
        label=a.contract_title,
        lang=a.lang,
        source_key=a.publication_id,
        source_key_scheme="simap/PublicationId",
    )
    agency = ObservedNode(
        type=NodeType.AGENCY,
        label=a.agency_name,
        lang=a.lang,
        source_key=a.agency_uid if a.agency_uid else None,
        source_key_scheme="zefix/UID" if a.agency_uid else None,
    )
    supplier = ObservedNode(
        type=NodeType.COMPANY,
        label=a.supplier_name,
        lang=a.lang,
        source_key=a.supplier_uid if a.supplier_uid else None,
        source_key_scheme="zefix/UID" if a.supplier_uid else None,
    )

    entities = [
        EntityObservation(source_id=SOURCE_ID, document=doc, node=n,
                          extraction_method=_METHOD, confidence=_CONFIDENCE)
        for n in (agency, contract, supplier)
    ]
    attrs = {"amount": str(a.amount)} if a.amount is not None else {}
    edges = [
        Observation(
            source_id=SOURCE_ID, document=doc, predicate=Predicate.RECEIVED_CONTRACT,
            subject=supplier, object=contract, validity=validity,
            extraction_method=_METHOD, confidence=_CONFIDENCE, attributes=attrs,
        ),
        Observation(
            source_id=SOURCE_ID, document=doc, predicate=Predicate.ASSOCIATED_WITH,
            subject=agency, object=contract, validity=validity,
            extraction_method=_METHOD, confidence=_CONFIDENCE,
        ),
    ]
    return entities, edges


def parse_award(payload: dict[str, Any]) -> SimapAward:
    """Best-effort parse of a structured simap/opendata.swiss award record into a SimapAward."""
    return SimapAward(
        publication_id=str(payload.get("id") or payload.get("publicationId") or ""),
        award_date=date.fromisoformat(str(payload["date"])[:10]),
        contract_title=payload.get("title") or payload.get("contractTitle") or "",
        agency_name=payload.get("agency") or payload.get("contractingAuthority") or "",
        supplier_name=payload.get("supplier") or payload.get("contractor") or "",
        supplier_uid=payload.get("supplierUid"),
        agency_uid=payload.get("agencyUid"),
        amount=payload.get("amount"),
        url=payload.get("url", ""),
    )
