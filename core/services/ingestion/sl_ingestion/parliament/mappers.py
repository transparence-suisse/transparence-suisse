"""Pure mappers: one Swiss Parliament OData row → Tier-1 observations.

These functions are deliberately side-effect-free (no network, no DB) so they can be unit
tested against fixtures — the fixtures are the contract for the live field names. Each mapper
builds its own ``DocumentRef`` by hashing the row JSON, giving real, verifiable provenance.

Field-name access is tolerant (multiple candidates) because the OData schema uses slightly
different names across entity sets and language variants.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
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

SOURCE_ID = "parliament_odata"
_SOURCE = get_source(SOURCE_ID)
_METHOD = ExtractionMethod.API_STRUCTURED
_CONFIDENCE = base_confidence(_SOURCE, _METHOD)

_PN_SCHEME = "parliament/PersonNumber"
_ODATA_DATE_RE = re.compile(r"/Date\((\d+)")


def _first(row: dict[str, Any], *names: str) -> Any:
    for n in names:
        if n in row and row[n] not in (None, ""):
            return row[n]
    return None


def _parse_date(value: Any) -> date | None:
    """Handle ISO strings and the OData ``/Date(ms)/`` epoch format."""
    if not value:
        return None
    if isinstance(value, str):
        m = _ODATA_DATE_RE.search(value)
        if m:
            from datetime import UTC, datetime

            return datetime.fromtimestamp(int(m.group(1)) / 1000, tz=UTC).date()
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _validity(row: dict[str, Any]) -> ValidityPeriod:
    return ValidityPeriod(
        valid_from=_parse_date(_first(row, "DateJoining", "DateElection", "DateFrom")),
        valid_to=_parse_date(_first(row, "DateLeaving", "DateTo")),
    )


def _doc(entity_set: str, row: dict[str, Any]) -> DocumentRef:
    content = json.dumps(row, sort_keys=True, ensure_ascii=False).encode()
    record_id = str(_first(row, "ID", "PersonNumber", "CommitteeNumber") or "")
    return DocumentRef.from_content(
        source_id=SOURCE_ID,
        uri=f"{_SOURCE.base_url}/{entity_set}",
        content=content,
        media_type="application/json",
        source_record_id=f"{entity_set}/{record_id}" if record_id else entity_set,
    )


def _lang(row: dict[str, Any]) -> Lang | None:
    raw = _first(row, "Language")
    if not raw:
        return None
    try:
        return Lang(str(raw).lower())
    except ValueError:
        return None


# Placeholder values the OData service uses for "no data" — never store these as facts.
_EMPTY_VALUES = {"", "-", "none", "null"}


def _person_node(row: dict[str, Any], *, extra: dict[str, str] | None = None) -> ObservedNode:
    first = _first(row, "FirstName") or ""
    last = _first(row, "LastName", "OfficialName") or ""
    label = f"{first} {last}".strip() or str(_first(row, "PersonNumber") or "")
    attrs: dict[str, str] = {}
    for key, *cands in (
        ("first_name", "FirstName"),
        ("last_name", "LastName", "OfficialName"),
        ("official_name", "OfficialName"),
        ("gender", "GenderAsString"),
        ("date_of_birth", "DateOfBirth"),
        ("date_of_death", "DateOfDeath"),
        ("title", "TitleText", "Title"),
        ("canton", "CantonName", "CantonAbbreviation"),
        # Richer biographical / administrative fields (from MemberCouncil / Person).
        ("birth_place_city", "PlaceOfBirthCity", "BirthPlace_City"),
        ("birth_place_canton", "PlaceOfBirthCanton", "BirthPlace_Canton"),
        ("citizenship", "Citizenship", "Nationality"),
        ("native_language", "NativeLanguage"),
        ("marital_status", "MaritalStatusText"),
        ("number_of_children", "NumberOfChildren"),
        ("military_rank", "MilitaryRankText"),
        ("mandate_text", "Mandates"),
        ("additional_activity", "AdditionalActivity"),
    ):
        val = _first(row, *cands)
        if val is not None and str(val).strip().casefold() not in _EMPTY_VALUES:
            attrs[key] = str(val).strip()
    if extra:
        for k, v in extra.items():
            if str(v).strip().casefold() not in _EMPTY_VALUES:
                attrs[k] = str(v).strip()
    return ObservedNode(
        type=NodeType.PERSON,
        label=label,
        lang=_lang(row),
        source_key=str(_first(row, "PersonNumber") or ""),
        source_key_scheme=_PN_SCHEME,
        attributes=attrs,
    )


def occupation_attrs(row: dict[str, Any]) -> dict[str, str]:
    """Extract profession fields from a ``PersonOccupation`` row → person attributes."""
    out: dict[str, str] = {}
    for key, *cands in (
        ("occupation", "OccupationName"),
        ("employer", "Employer"),
        ("job_title", "JobTitle"),
    ):
        v = _first(row, *cands)
        if v is not None and str(v).strip().casefold() not in _EMPTY_VALUES:
            out[key] = str(v).strip()
    return out


# --- interest-declaration role classification (DE/FR/IT) ---
# Maps role keywords to the structural predicate. Order matters: more specific first.
_ROLE_RULES: tuple[tuple[Predicate, tuple[str, ...]], ...] = (
    (
        Predicate.BOARD_MEMBER_OF,
        (
            "verwaltungsrat", "verwaltungsrätin", "stiftungsrat", "vorstand", "präsident",
            "präsidentin", "conseil d'administration", "administrateur", "administratrice",
            "comité", "président", "présidente", "consiglio di amministrazione", "presidente",
        ),
    ),
    (
        Predicate.CONSULTANT_FOR,
        ("berater", "beirat", "conseiller", "consulente", "advisory"),
    ),
    (
        Predicate.MEMBER_OF,
        ("mitglied", "membre", "membro"),
    ),
)


def classify_interest_role(role: str | None) -> Predicate:
    """Map a declared role string to a structural predicate. Unknown → HAS_MANDATE_IN."""
    if not role:
        return Predicate.HAS_MANDATE_IN
    low = role.casefold()
    for predicate, keywords in _ROLE_RULES:
        if any(k in low for k in keywords):
            return predicate
    return Predicate.HAS_MANDATE_IN


# Real Parliament `OrganizationTypeText` values describe the *body* the person sits in.
# These are stronger predicate signals than the free-text role.
_BOARD_BODIES = (
    "verwaltungsrat", "stiftungsrat", "vorstand", "aufsichtsrat", "direktion",
    "geschäftsleitung", "geschaftsleitung", "zentralvorstand",
)
_ADVISORY_BODIES = ("beirat", "patronat")


def classify_interest_predicate(role: str | None, body: str | None) -> Predicate:
    """Prefer the governing-body type (`OrganizationTypeText`) when present, else the role text."""
    b = (body or "").casefold()
    if any(k in b for k in _BOARD_BODIES):
        return Predicate.BOARD_MEMBER_OF
    if any(k in b for k in _ADVISORY_BODIES):
        return Predicate.CONSULTANT_FOR
    return classify_interest_role(role)


# Real `InterestTypeText` legal forms → organisation subtype. Ordered most specific first.
_ORG_FORM_RULES: tuple[tuple[NodeType, tuple[str, ...]], ...] = (
    (NodeType.FOUNDATION, ("stiftung", "fondation", "fondazione")),
    (NodeType.ASSOCIATION, ("verein", "association", "associazione")),
    (NodeType.AGENCY, ("körperschaft des öffentlichen", "öffentlich-rechtliche anstalt",
                       "anstalt", "öffentlich")),
    (NodeType.COMPANY, ("aktiengesellschaft", "gesellschaft", "genossenschaft", "gmbh",
                        "société", "sàrl", "coopérative", "ag", "sa")),
)


def classify_org_type(legal_form: str | None) -> NodeType:
    """Map an `InterestTypeText` legal form to an organisation subtype. Unknown → ORGANIZATION."""
    if not legal_form:
        return NodeType.ORGANIZATION
    low = legal_form.casefold()
    for node_type, keywords in _ORG_FORM_RULES:
        if any(k in low for k in keywords):
            return node_type
    return NodeType.ORGANIZATION


def map_person(row: dict[str, Any], *, extra: dict[str, str] | None = None) -> EntityObservation:
    """``Person`` / ``MemberCouncil`` row → a PERSON entity observation.

    ``extra`` carries attributes assembled from related entity sets (e.g. the current occupation
    from ``PersonOccupation``); they are merged onto the person, which the resolver coalesces by
    PersonNumber so one canonical person holds the full administrative picture.
    """
    return EntityObservation(
        source_id=SOURCE_ID,
        document=_doc("Person", row),
        node=_person_node(row, extra=extra),
        extraction_method=_METHOD,
        confidence=_CONFIDENCE,
    )


def map_committee(row: dict[str, Any]) -> EntityObservation:
    """``Committee`` row → a COMMITTEE entity observation."""
    name = _first(row, "CommitteeName", "Abbreviation") or ""
    attrs = {}
    for key, *cands in (
        ("abbreviation", "Abbreviation"),
        ("committee_number", "CommitteeNumber"),
        ("council", "CouncilName"),
    ):
        v = _first(row, *cands)
        if v is not None:
            attrs[key] = str(v)
    return EntityObservation(
        source_id=SOURCE_ID,
        document=_doc("Committee", row),
        node=ObservedNode(
            type=NodeType.COMMITTEE,
            label=str(name),
            lang=_lang(row),
            source_key=str(_first(row, "CommitteeNumber") or "") or None,
            source_key_scheme="parliament/CommitteeNumber"
            if _first(row, "CommitteeNumber")
            else None,
            attributes=attrs,
        ),
        extraction_method=_METHOD,
        confidence=_CONFIDENCE,
    )


def map_member_committee(row: dict[str, Any]) -> list[Observation]:
    """``MemberCommittee`` row → a PERSON -SITS_ON_COMMITTEE-> COMMITTEE observation."""
    person = _person_node(row)
    committee_name = _first(row, "CommitteeName", "Abbreviation") or ""
    committee = ObservedNode(
        type=NodeType.COMMITTEE,
        label=str(committee_name),
        lang=_lang(row),
        source_key=str(_first(row, "CommitteeNumber") or "") or None,
        source_key_scheme="parliament/CommitteeNumber" if _first(row, "CommitteeNumber") else None,
    )
    attrs = {}
    function = _first(row, "CommitteeFunctionName", "CommitteeFunction", "Function", "Funktion")
    if function:
        attrs["function"] = str(function)
    return [
        Observation(
            source_id=SOURCE_ID,
            document=_doc("MemberCommittee", row),
            predicate=Predicate.SITS_ON_COMMITTEE,
            subject=person,
            object=committee,
            validity=_validity(row),
            extraction_method=_METHOD,
            confidence=_CONFIDENCE,
            attributes=attrs,
        )
    ]


def map_member_council(row: dict[str, Any]) -> list[Observation]:
    """``MemberCouncil`` row → PERSON memberships in COUNCIL / PARTY / PARLIAMENTARY_GROUP."""
    person = _person_node(row)
    validity = _validity(row)
    out: list[Observation] = []

    def membership(label: str | None, node_type: NodeType) -> None:
        if not label:
            return
        out.append(
            Observation(
                source_id=SOURCE_ID,
                document=_doc("MemberCouncil", row),
                predicate=Predicate.MEMBER_OF,
                subject=person,
                object=ObservedNode(type=node_type, label=str(label), lang=_lang(row)),
                validity=validity,
                extraction_method=_METHOD,
                confidence=_CONFIDENCE,
            )
        )

    membership(_first(row, "CouncilName"), NodeType.COUNCIL)
    membership(_first(row, "PartyName"), NodeType.PARTY)
    membership(_first(row, "ParlGroupName"), NodeType.PARLIAMENTARY_GROUP)
    return out


def map_person_interest(row: dict[str, Any]) -> list[Observation]:
    """``PersonInterest`` (Interessenbindung) row → a PERSON → organisation observation.

    Real Parliament fields: ``InterestName`` = organisation name; ``InterestTypeText`` = legal
    form (→ org subtype); ``OrganizationTypeText`` = governing body (→ predicate);
    ``FunctionInAgencyText`` = role. Older fixture field names are accepted as fallbacks.
    The org subtype is classified from the legal form; if unknown it stays the provisional
    ORGANIZATION type (later reconcilable against Zefix).
    """
    org_name = _first(row, "InterestName", "Description", "Name", "OrganizationName")
    if not org_name:
        return []
    role = _first(row, "FunctionInAgencyText", "FunctionInAgency", "Function", "Funktion", "Role")
    body = _first(row, "OrganizationTypeText", "OrganizationType")
    legal_form = _first(row, "InterestTypeText", "InterestType")
    predicate = classify_interest_predicate(
        role if isinstance(role, str) else None, body if isinstance(body, str) else None
    )
    org_type = classify_org_type(legal_form if isinstance(legal_form, str) else None)
    attrs: dict[str, str] = {}
    if role:
        attrs["declared_role"] = str(role)
    if body:
        attrs["body"] = str(body)
    if legal_form:
        attrs["legal_form"] = str(legal_form)
    paid = _first(row, "Paid")
    if paid is not None:
        attrs["paid"] = str(paid)
    return [
        Observation(
            source_id=SOURCE_ID,
            document=_doc("PersonInterest", row),
            predicate=predicate,
            subject=_person_node(row),
            object=ObservedNode(type=org_type, label=str(org_name), lang=_lang(row)),
            validity=_validity(row),
            extraction_method=_METHOD,
            confidence=_CONFIDENCE,
            attributes=attrs,
        )
    ]


def classify_vote_decision(decision_text: str | None) -> Predicate | None:
    """Map a Parliament ``DecisionText`` to a vote predicate. Abstentions/absences → None (skip)."""
    if not decision_text:
        return None
    low = decision_text.casefold().strip()
    if low in ("ja", "oui", "sì", "si", "yes") or low.startswith(("ja ", "oui")):
        return Predicate.VOTED_FOR
    if low in ("nein", "non", "no") or low.startswith(("nein", "non")):
        return Predicate.VOTED_AGAINST
    return None


def _vote_node(row: dict[str, Any]) -> ObservedNode:
    label = _first(row, "Subject", "BillTitle", "BusinessTitle") or str(_first(row, "IdVote", "ID"))
    vote_id = _first(row, "IdVote", "ID")
    return ObservedNode(
        type=NodeType.PARLIAMENTARY_VOTE,
        label=str(label),
        lang=_lang(row),
        source_key=str(vote_id) if vote_id else None,
        source_key_scheme="parliament/IdVote" if vote_id else None,
    )


def map_vote(row: dict[str, Any]) -> EntityObservation:
    """``Vote`` row → a PARLIAMENTARY_VOTE entity observation."""
    attrs = {}
    for key, *cands in (
        ("business", "BusinessTitle", "BusinessNumber"),
        ("subject", "Subject"),
        ("meaning_yes", "MeaningYes"),
        ("meaning_no", "MeaningNo"),
    ):
        v = _first(row, *cands)
        if v is not None:
            attrs[key] = str(v)
    return EntityObservation(
        source_id=SOURCE_ID,
        document=_doc("Vote", row),
        node=_vote_node(row),
        validity=ValidityPeriod(valid_from=_parse_date(_first(row, "VoteEnd"))),
        extraction_method=_METHOD,
        confidence=_CONFIDENCE,
    )


def map_voting(row: dict[str, Any]) -> list[Observation]:
    """``Voting`` row → a PERSON -VOTED_FOR/AGAINST-> PARLIAMENTARY_VOTE observation."""
    predicate = classify_vote_decision(
        _first(row, "DecisionText") if isinstance(_first(row, "DecisionText"), str) else None
    )
    if predicate is None:
        return []
    voted_on = _parse_date(_first(row, "VoteEnd"))
    return [
        Observation(
            source_id=SOURCE_ID,
            document=_doc("Voting", row),
            predicate=predicate,
            subject=_person_node(row),
            object=_vote_node(row),
            validity=ValidityPeriod(valid_from=voted_on, valid_to=voted_on),
            extraction_method=_METHOD,
            confidence=_CONFIDENCE,
        )
    ]


def classify_business_role(role_name: str | None) -> Predicate | None:
    """Map a ``BusinessRole.RoleName`` to an authorship predicate. Author / co-signer carry the
    legislative-activity signal; other roles (spokesperson, etc.) are skipped → None."""
    if not role_name:
        return None
    low = role_name.casefold()
    if "urheber" in low or "auteur" in low or "autore" in low:
        return Predicate.AUTHORED
    if "unterzeichner" in low or "cosignataire" in low or "cofirmatario" in low:
        return Predicate.CO_SIGNED
    return None


def _business_node(row: dict[str, Any]) -> ObservedNode:
    title = _first(row, "BusinessTitle", "Title") or str(_first(row, "BusinessNumber", "ID") or "")
    number = _first(row, "BusinessNumber", "ID")
    attrs: dict[str, str] = {}
    for key, *cands in (
        ("business_type", "BusinessTypeName"),
        ("business_type_abbr", "BusinessTypeAbbreviation"),
        ("short_number", "BusinessShortNumber"),
    ):
        v = _first(row, *cands)
        if v is not None and str(v).strip().casefold() not in _EMPTY_VALUES:
            attrs[key] = str(v).strip()
    return ObservedNode(
        type=NodeType.PARLIAMENTARY_BUSINESS,
        label=str(title),
        lang=_lang(row),
        source_key=str(number) if number else None,
        source_key_scheme="parliament/BusinessNumber" if number else None,
        attributes=attrs,
    )


def map_business_role(row: dict[str, Any]) -> list[Observation]:
    """``BusinessRole`` row → PERSON -AUTHORED/CO_SIGNED-> PARLIAMENTARY_BUSINESS.

    The role-holder is identified by ``MemberCouncilNumber`` (== PersonNumber); the person's real
    name arrives from the MemberCouncil entity observation and the resolver coalesces by anchor.
    """
    predicate = classify_business_role(
        _first(row, "RoleName") if isinstance(_first(row, "RoleName"), str) else None
    )
    member = _first(row, "MemberCouncilNumber")
    if predicate is None or not member:
        return []  # only person authorship/co-signing; group/canton/committee roles skipped
    person = ObservedNode(
        type=NodeType.PERSON,
        label=str(member),
        lang=_lang(row),
        source_key=str(member),
        source_key_scheme=_PN_SCHEME,
    )
    submitted = _parse_date(_first(row, "BusinessSubmissionDate"))
    return [
        Observation(
            source_id=SOURCE_ID,
            document=_doc("BusinessRole", row),
            predicate=predicate,
            subject=person,
            object=_business_node(row),
            validity=ValidityPeriod(valid_from=submitted),
            extraction_method=_METHOD,
            confidence=_CONFIDENCE,
            attributes={"role": str(_first(row, "RoleName") or "")},
        )
    ]


def map_rows(entity_set: str, rows: Sequence[dict[str, Any]]) -> tuple[
    list[EntityObservation], list[Observation]
]:
    """Dispatch a batch of rows from ``entity_set`` to the right mapper.

    Returns ``(entity_observations, relationship_observations)``.
    """
    entities: list[EntityObservation] = []
    edges: list[Observation] = []
    for row in rows:
        if entity_set in ("Person", "MemberCouncil", "MemberCouncilHistory"):
            entities.append(map_person(row))
        if entity_set == "Committee":
            entities.append(map_committee(row))
        elif entity_set == "Vote":
            entities.append(map_vote(row))
        elif entity_set == "MemberCommittee":
            edges.extend(map_member_committee(row))
        elif entity_set in ("MemberCouncil", "MemberCouncilHistory"):
            edges.extend(map_member_council(row))
        elif entity_set == "PersonInterest":
            edges.extend(map_person_interest(row))
        elif entity_set == "Voting":
            edges.extend(map_voting(row))
        elif entity_set == "BusinessRole":
            edges.extend(map_business_role(row))
    return entities, edges
