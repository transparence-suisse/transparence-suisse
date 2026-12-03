"""Parliament-side adapters: members, committees, factions, interests, occupations,
Art. 63 group register, Art. 69 access passes and cantonal interest registers.

Registered adapters (name -> harvested files -> ledger source):

====================== ===================================================== ==========================
parliament_members      politicians                                           parliament_odata
parliament_committees   committees, committee_memberships,                    parliament_odata
                        person_committee_history (+politicians)
parliament_factions     person_party_history (despite the file name these     parliament_odata
                        rows are *Fraktionen*, i.e. parliamentary groups)
parliament_former_members former_members (MemberCouncilHistory, DE)            parliament_odata
parliament_interests    person_interest                                       parliament_odata
parliament_mandates     mandates (+politicians)                               lobbywatch (rows whose own
                                                                              ``source`` is the parlament.ch
                                                                              register -> parliament_odata)
parliament_occupations  occupations (+politicians)                            parliament_odata
parl_groups             parl_groups (+politicians)                            parl_groups_register
parl_access             badges (current PDF), badge_history (Wayback)         parl_access_register /
                                                                              internet_archive
cantonal_interests      cantonal_interests                                    cantonal_interest_registers
====================== ===================================================== ==========================

Keys
----
* MPs: ``parliament/PersonNumber`` (as in the OData mapper). Files that carry only a name
  ("Last First", as in the group and pass registers) are matched to ``politicians.json`` on the
  exact casefolded name (unique in the file); unmatched names stay label-only.
* Committees: ``parliament/CommitteeNumber`` where the file has the number; history rows carry
  only a name and stay label-only.
* Cantonal MPs: the cantonal files carry no member id -> label-only PERSON nodes with the canton
  as attribute. Orgs are label-only everywhere (Lobbywatch organisation UUIDs are not a public
  key scheme).

Interest register: declared function -> predicate (PersonInterest ``role`` x legal form)
---------------------------------------------------------------------------------------
Legal form (``interest_type``) -> object node type: Verein -> ASSOCIATION; Aktiengesellschaft,
GmbH, Kollektiv-/Kommanditgesellschaft -> COMPANY; Stiftung / oeffentlich-rechtliche Stiftung ->
FOUNDATION; Kommission, Eidg. Kommission, oeffentlich-rechtliche Anstalt, Koerperschaft des
oeffentlichen Rechts -> AGENCY; Genossenschaft, Einfache Gesellschaft, "Keine Angaben" ->
ORGANIZATION (legal form kept as attribute ``legal_form``).

* Praesident/Vizepraesident/Co-Praesident/Geschaeftsfuehrer/Direktor -> BOARD_MEMBER_OF
* Berater/Experte                                                    -> CONSULTANT_FOR
* Gesellschafter in GmbH/Kollektiv/Kommandit (COMPANY)               -> SHAREHOLDER_OF
* Mitglied: COMPANY or FOUNDATION -> BOARD_MEMBER_OF (Verwaltungs-/Stiftungsrat);
            ASSOCIATION/ORGANIZATION -> MEMBER_OF; AGENCY -> HAS_MANDATE_IN
* everything else (Beirat, Delegierte, Ersatzmitglied, Sekretaer, Ombudsperson, Vertreter einer
  Behoerde, "Keine Angaben") -> HAS_MANDATE_IN
The ``paid`` flag is kept as observation attribute ``paid`` ("true"/"false"); the declared role
as ``role``; ``modified`` is the register's modification date (an attribute, not a validity).

Lobbywatch mandates: the file itself types every row HAS_MANDATE_IN; only praesident /
vizepraesident / geschaeftsfuehrend are upgraded to BOARD_MEMBER_OF. ``is_paid`` null = unknown
(no attribute written).

Cantonal registers: BS "Fuehrung und Aufsicht" -> BOARD_MEMBER_OF when the role names a governing
function (Vorstand, VR, SR, Praesident, Geschaeftsleitung, ...), MEMBER_OF for plain "Mitglied"/"M",
else HAS_MANDATE_IN; BS "staatliche Kommission" -> HAS_MANDATE_IN (AGENCY); BL "Leitungs- und
Aufsichtsgremien" / "leitende Gremien" -> BOARD_MEMBER_OF, "Berufliche Taetigkeit" -> EMPLOYED_BY,
"politische Aemter" -> HAS_MANDATE_IN; BE (categories A-E, no role) -> HAS_MANDATE_IN with the
category kept as attribute (the letters are not interpreted). Validity only from ``start``/``end``.

Access passes: NEVER a node, name or raw field for the pass holder. Only (MP, represented
organisation) pairs; identical pairs of one register are aggregated into ``badge_count``.
Current PDF: no validity, ``register_date`` attribute. History: valid_from/valid_to = first/last
Wayback capture in which the pair was listed (attribute ``validity_basis``).
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from sl_provenance import (
    EntityObservation,
    ExtractionMethod,
    Observation,
    ObservedNode,
    base_confidence,
    get_source,
)
from sl_schema import NodeType, Predicate, ValidityPeriod
from sl_schema.vocab import validate_edge_types

from st_adapters.base import Adapter, AdapterResult, doc_for_file, register

_PN = "parliament/PersonNumber"
_CN = "parliament/CommitteeNumber"
_API = ExtractionMethod.API_STRUCTURED
_RULE = ExtractionMethod.RULE_BASED


# ----------------------------------------------------------------------------- helpers
@lru_cache(maxsize=None)
def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _conf(source_id: str, method: ExtractionMethod) -> float:
    return base_confidence(get_source(source_id), method)


def _d(value: Any) -> date | None:
    if not value or not isinstance(value, str):
        return None
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", value)
    try:
        if m:
            return date(int(m[3]), int(m[2]), int(m[1]))
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _validity(start: Any, end: Any) -> ValidityPeriod | None:
    """None when the dates are inverted (caller skips)."""
    try:
        return ValidityPeriod(valid_from=_d(start), valid_to=_d(end))
    except ValueError:
        return None


def _attrs(**kw: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in kw.items():
        if v is None or v == "":
            continue
        out[k] = ("true" if v else "false") if isinstance(v, bool) else str(v).strip()
    return out


def _bool(v: Any) -> bool | None:
    return v if isinstance(v, bool) else None


def _name_key(label: str) -> str:
    """Order-insensitive, diacritic-folded token key (``Last First`` == ``First Last``)."""
    folded = unicodedata.normalize("NFKD", label.casefold())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return " ".join(sorted(re.sub(r"[^a-z0-9]+", " ", folded).split()))


class _Politicians:
    """Lookups over politicians.json (PersonNumber, uuid, name)."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.by_pn = {r["person_number"]: r for r in rows}
        self.by_uuid = {r["id"]: r for r in rows}
        self.by_last_first = {f"{r['last_name']} {r['first_name']}".casefold(): r for r in rows}
        self.by_first_last = {f"{r['first_name']} {r['last_name']}".casefold(): r for r in rows}

    def person(self, pn: int | str, name: str | None = None) -> ObservedNode:
        row = self.by_pn.get(int(pn))
        label = row["full_name"] if row else (name or str(pn))
        return ObservedNode(
            type=NodeType.PERSON, label=label, source_key=str(pn), source_key_scheme=_PN
        )

    def by_name(self, name: str, order: str, **node_attrs: Any) -> ObservedNode:
        idx = self.by_last_first if order == "last_first" else self.by_first_last
        row = idx.get(name.strip().casefold())
        if row:
            return self.person(row["person_number"])
        return ObservedNode(
            type=NodeType.PERSON,
            label=name.strip(),
            attributes=_attrs(name_order=order, **node_attrs),
        )


class _FormerMembers:
    """Name -> PersonNumber index over former_members.json, with the council stints per number."""

    def __init__(self, doc: dict[str, Any]) -> None:
        self.stints: dict[int, list[tuple[date, date]]] = {}
        self.labels: dict[int, str] = {}
        self.by_key: dict[str, set[int]] = {}
        for r in doc["members"]:
            pn = r["person_number"]
            start = _d(r.get("from"))
            if start is None:
                continue
            self.stints.setdefault(pn, []).append((start, _d(r.get("to")) or date.max))
            first, last = (r.get("first_name") or "").strip(), (r.get("last_name") or "").strip()
            self.labels.setdefault(pn, f"{first} {last}".strip() or r["name"])
            for nm in (f"{first} {last}", r.get("name") or ""):
                if nm.strip():
                    self.by_key.setdefault(_name_key(nm), set()).add(pn)

    def anchor(self, name: str, start: date | None, end: date | None) -> tuple[ObservedNode | None, str]:
        """Exact normalised name AND a stint overlapping [start, end]; else (None, reason)."""
        cands = self.by_key.get(_name_key(name), set())
        if not cands:
            return None, "no_name_match"
        if len(cands) > 1:
            return None, "ambiguous_name"
        pn = next(iter(cands))
        lo, hi = start or date.min, end or date.max
        if not any(s <= hi and lo <= e for s, e in self.stints[pn]):
            return None, "period_mismatch"
        return (
            ObservedNode(
                type=NodeType.PERSON, label=self.labels[pn], source_key=str(pn), source_key_scheme=_PN
            ),
            "",
        )


def _former(data: Path) -> _FormerMembers | None:
    path = data / "former_members.json"
    return _FormerMembers(_load(path)) if path.exists() else None


def _pols(data: Path) -> _Politicians:
    return _Politicians(_load(data / "politicians.json"))


def _emit_edge(
    res: AdapterResult,
    *,
    source_id: str,
    method: ExtractionMethod,
    path: Path,
    record_id: str,
    predicate: Predicate,
    subject: ObservedNode,
    obj: ObservedNode,
    validity: ValidityPeriod | None = None,
    attributes: dict[str, str] | None = None,
) -> None:
    try:
        validate_edge_types(predicate, subject.type, obj.type)
    except ValueError:
        res.skip(f"edge type invalid: {subject.type}-{predicate}->{obj.type}")
        return
    res.observations.append(
        Observation(
            source_id=source_id,
            document=doc_for_file(source_id, path, record_id),
            predicate=predicate,
            subject=subject,
            object=obj,
            validity=validity or ValidityPeriod(),
            extraction_method=method,
            confidence=_conf(source_id, method),
            attributes=attributes or {},
        )
    )


def _emit_entity(
    res: AdapterResult,
    *,
    source_id: str,
    method: ExtractionMethod,
    path: Path,
    record_id: str,
    node: ObservedNode,
    validity: ValidityPeriod | None = None,
) -> None:
    res.entities.append(
        EntityObservation(
            source_id=source_id,
            document=doc_for_file(source_id, path, record_id),
            node=node,
            validity=validity or ValidityPeriod(),
            extraction_method=method,
            confidence=_conf(source_id, method),
        )
    )


# ----------------------------------------------------------------------------- members
def run_members(data: Path) -> AdapterResult:
    res = AdapterResult()
    path = data / "politicians.json"
    pols = _load(path)
    seen: set[tuple[NodeType, str]] = set()
    sid = "parliament_odata"
    for r in pols:
        pn = r["person_number"]
        rid = f"politicians/{pn}"
        node = ObservedNode(
            type=NodeType.PERSON,
            label=r["full_name"],
            source_key=str(pn),
            source_key_scheme=_PN,
            attributes=_attrs(
                first_name=r["first_name"],
                last_name=r["last_name"],
                council=r["council"],
                chamber=r["chamber"],
                canton=r["canton"],
                party=r["party"],
                birth_year=r["birth_year"],
                gender=r["gender"],
            ),
        )
        _emit_entity(res, source_id=sid, method=_API, path=path, record_id=rid, node=node)
        person = ObservedNode(
            type=NodeType.PERSON, label=r["full_name"], source_key=str(pn), source_key_scheme=_PN
        )
        party = r["party"]
        if party and party != "Other":
            pn_node = ObservedNode(
                type=NodeType.PARTY, label=party, attributes=_attrs(full_name=r["party_full"])
            )
            if (NodeType.PARTY, party) not in seen:
                seen.add((NodeType.PARTY, party))
                _emit_entity(
                    res, source_id=sid, method=_API, path=path, record_id=f"party/{party}", node=pn_node
                )
            _emit_edge(
                res, source_id=sid, method=_API, path=path, record_id=f"{rid}/party",
                predicate=Predicate.MEMBER_OF, subject=person, obj=pn_node,
            )
        else:
            res.skip("member without a named party (party 'Other'/empty): no party edge")
        council = r["council"]
        if council in ("Nationalrat", "Ständerat"):
            c_node = ObservedNode(type=NodeType.COUNCIL, label=council)
            if (NodeType.COUNCIL, council) not in seen:
                seen.add((NodeType.COUNCIL, council))
                _emit_entity(
                    res, source_id=sid, method=_API, path=path, record_id=f"council/{council}", node=c_node
                )
            _emit_edge(
                res, source_id=sid, method=_API, path=path, record_id=f"{rid}/council",
                predicate=Predicate.MEMBER_OF, subject=person, obj=c_node,
            )
        else:
            res.skip("member not in Nationalrat/Staenderat (Bundesrat/empty): no council edge")
    return res


# ----------------------------------------------------------------------------- former members
def run_former_members(data: Path) -> AdapterResult:
    """One PERSON entity per council stint (name, council, canton, faction, period).

    Supplies the names the history files lack, so ``person_anchor`` can key former members.
    """
    res = AdapterResult()
    path = data / "former_members.json"
    for r in _load(path)["members"]:
        pn = r["person_number"]
        first, last = (r.get("first_name") or "").strip(), (r.get("last_name") or "").strip()
        label = f"{first} {last}".strip() or (r.get("name") or "").strip()
        if not label:
            res.skip("former member row without a name")
            continue
        v = _validity(r.get("from"), r.get("to"))
        if v is None:
            res.skip("former member stint with inverted dates")
            continue
        node = ObservedNode(
            type=NodeType.PERSON,
            label=label,
            source_key=str(pn),
            source_key_scheme=_PN,
            attributes=_attrs(
                context="POLITICIAN",
                official_name=r.get("name"),
                first_name=first,
                last_name=last,
                council=r.get("council"),
                canton=r.get("canton"),
                faction=r.get("faction"),
            ),
        )
        _emit_entity(
            res, source_id="parliament_odata", method=_API, path=path,
            record_id=f"former_members/{pn}/{r.get('council')}/{r.get('from')}", node=node, validity=v,
        )
    return res


# ----------------------------------------------------------------------------- committees
def run_committees(data: Path) -> AdapterResult:
    res = AdapterResult()
    sid = "parliament_odata"
    pols = _pols(data)
    cpath = data / "committees.json"
    by_uuid: dict[str, ObservedNode] = {}
    for c in _load(cpath):
        node = ObservedNode(
            type=NodeType.COMMITTEE,
            label=c["name_de"],
            source_key=str(c["committee_number"]) if c.get("committee_number") else None,
            source_key_scheme=_CN if c.get("committee_number") else None,
            attributes=_attrs(
                abbreviation=c["abbreviation"],
                chamber=c["chamber"],
                committee_type=c["committee_type"],
            ),
        )
        if not node.label:
            res.skip("committee without name")
            continue
        by_uuid[c["id"]] = ObservedNode(
            type=NodeType.COMMITTEE, label=node.label,
            source_key=node.source_key, source_key_scheme=node.source_key_scheme,
        )
        _emit_entity(
            res, source_id=sid, method=_API, path=cpath,
            record_id=f"committees/{c['committee_number']}", node=node,
        )
    mpath = data / "committee_memberships.json"
    for m in _load(mpath):
        pol = pols.by_uuid.get(m["politician_id"])
        com = by_uuid.get(m["committee_id"])
        if pol is None or com is None:
            res.skip("committee membership with unknown politician or committee")
            continue
        _emit_edge(
            res, source_id=sid, method=_API, path=mpath,
            record_id=f"committee_memberships/{m['id']}",
            predicate=Predicate.SITS_ON_COMMITTEE,
            subject=pols.person(pol["person_number"]), obj=com,
            attributes=_attrs(role=m["role"], is_current=m["is_current"]),
        )
    hpath = data / "person_committee_history.json"
    for i, h in enumerate(_load(hpath)):
        if not h["committee"]:
            res.skip("committee history row without committee name")
            continue
        v = _validity(h["from"], h["to"])
        if v is None:
            res.skip("committee history row with inverted dates")
            continue
        com = ObservedNode(
            type=NodeType.COMMITTEE, label=h["committee"],
            attributes=_attrs(abbreviation=h["abbr"], council=h["council"]),
        )
        _emit_edge(
            res, source_id=sid, method=_API, path=hpath,
            record_id=f"person_committee_history/{h['person_number']}/{h['committee']}/{h['from']}",
            predicate=Predicate.SITS_ON_COMMITTEE,
            subject=pols.person(h["person_number"]), obj=com, validity=v,
        )
    return res


# ----------------------------------------------------------------------------- factions
def run_factions(data: Path) -> AdapterResult:
    res = AdapterResult()
    sid = "parliament_odata"
    pols = _pols(data)
    path = data / "person_party_history.json"
    for h in _load(path):
        name = (h["group_name"] or "").strip()
        if not name or h["group"] == "—":
            res.skip("faction history row without a group")
            continue
        if name == "Fraktionslos" or h["group"] in ("FRAKTIONSLOS", "UNBEKANNT"):
            res.skip("faction history row: Fraktionslos/unknown is not a group")
            continue
        v = _validity(h["from"], h["to"])
        if v is None:
            res.skip("faction history row with inverted dates")
            continue
        grp = ObservedNode(
            type=NodeType.PARLIAMENTARY_GROUP, label=name, attributes=_attrs(code=h["group"])
        )
        _emit_edge(
            res, source_id=sid, method=_API, path=path,
            record_id=f"person_party_history/{h['person_number']}/{h['group']}/{h['from']}",
            predicate=Predicate.MEMBER_OF, subject=pols.person(h["person_number"]), obj=grp,
            validity=v,
        )
    return res


# ----------------------------------------------------------------------------- interests
_FORM_TYPE: dict[str, NodeType] = {
    "Verein": NodeType.ASSOCIATION,
    "Aktiengesellschaft": NodeType.COMPANY,
    "Gesellschaft mit beschränkter Haftung": NodeType.COMPANY,
    "Kollektivgesellschaft": NodeType.COMPANY,
    "Kommanditgesellschaft": NodeType.COMPANY,
    "Stiftung": NodeType.FOUNDATION,
    "Öffentlich-rechtliche Stiftung": NodeType.FOUNDATION,
    "Kommission": NodeType.AGENCY,
    "Eidgenössische Kommission": NodeType.AGENCY,
    "Öffentlich-rechtliche Anstalt": NodeType.AGENCY,
    "Körperschaft des öffentlichen Rechts": NodeType.AGENCY,
}
_PARTNER_FORMS = {"Gesellschaft mit beschränkter Haftung", "Kollektivgesellschaft", "Kommanditgesellschaft"}
_BOARD_ROLES = re.compile(r"^(co-)?(vize)?präsident|geschäftsführer|direktor", re.I)


def interest_predicate(role: str, form: str, otype: NodeType) -> Predicate:
    if _BOARD_ROLES.match(role):
        return Predicate.BOARD_MEMBER_OF
    if role.startswith(("Berater", "Experte")):
        return Predicate.CONSULTANT_FOR
    if role.startswith("Gesellschafter") and form in _PARTNER_FORMS:
        return Predicate.SHAREHOLDER_OF
    if role == "Mitglied":
        if otype in (NodeType.COMPANY, NodeType.FOUNDATION):
            return Predicate.BOARD_MEMBER_OF
        if otype in (NodeType.ASSOCIATION, NodeType.ORGANIZATION):
            return Predicate.MEMBER_OF
    return Predicate.HAS_MANDATE_IN


def run_interests(data: Path) -> AdapterResult:
    res = AdapterResult()
    sid = "parliament_odata"
    path = data / "person_interest.json"
    for r in _load(path):
        org = (r["interest"] or "").strip()
        if not org:
            res.skip("interest without organisation name")
            continue
        form = r["interest_type"] or ""
        otype = _FORM_TYPE.get(form, NodeType.ORGANIZATION)
        role = r["role"] or ""
        pred = interest_predicate(role, form, otype)
        person = ObservedNode(
            type=NodeType.PERSON, label=r["name"] or str(r["person_number"]),
            source_key=str(r["person_number"]), source_key_scheme=_PN,
        )
        obj = ObservedNode(
            type=otype, label=org,
            attributes=_attrs(legal_form=form if form != "Keine Angaben" else None),
        )
        _emit_edge(
            res, source_id=sid, method=_API, path=path,
            record_id=f"person_interest/{r['person_number']}|{org}|{role}",
            predicate=pred, subject=person, obj=obj,
            attributes=_attrs(
                paid=_bool(r["paid"]),
                role=role if role != "Keine Angaben" else None,
                modified=r["modified"],
            ),
        )
    return res


_MANDATE_BOARD = {"praesident", "vizepraesident", "geschaeftsfuehrend"}


def run_mandates(data: Path) -> AdapterResult:
    res = AdapterResult()
    pols = _pols(data)
    path = data / "mandates.json"
    for m in _load(path):
        pol = pols.by_uuid.get(m["politician_id"])
        org = (m["organization_name"] or "").strip()
        if pol is None:
            res.skip("mandate with unknown politician")
            continue
        if not org:
            res.skip("mandate without organisation name")
            continue
        sid = "lobbywatch" if m["source"] == "Lobbywatch" else "parliament_odata"
        role = (m["role_title"] or "").strip()
        pred = (
            Predicate.BOARD_MEMBER_OF if role.casefold() in _MANDATE_BOARD else Predicate.HAS_MANDATE_IN
        )
        _emit_edge(
            res, source_id=sid, method=_API, path=path, record_id=f"mandates/{m['id']}",
            predicate=pred, subject=pols.person(pol["person_number"]),
            obj=ObservedNode(
                type=NodeType.ORGANIZATION, label=org,
                attributes=_attrs(org_type=m["org_type"], industry_sector=m["industry_sector"]),
            ),
            attributes=_attrs(
                role=role, paid=_bool(m["is_paid"]), is_current=m["is_current"],
                source_document=m["source_document"],
            ),
        )
    return res


def run_occupations(data: Path) -> AdapterResult:
    res = AdapterResult()
    sid = "parliament_odata"
    pols = _pols(data)
    path = data / "occupations.json"
    for i, o in enumerate(_load(path)):
        employer = (o["employer"] or "").strip()
        if not employer:
            res.skip("occupation without employer")
            continue
        v = _validity(o["start"], o["end"])
        if v is None:
            res.skip("occupation with inverted dates")
            continue
        _emit_edge(
            res, source_id=sid, method=_API, path=path,
            record_id=f"occupations/{o['person_number']}|{employer}|{o['occupation']}|{o['start']}",
            predicate=Predicate.EMPLOYED_BY, subject=pols.person(o["person_number"]),
            obj=ObservedNode(type=NodeType.ORGANIZATION, label=employer),
            validity=v, attributes=_attrs(occupation=o["occupation"], job_title=o["job_title"]),
        )
    return res


# ----------------------------------------------------------------------------- groups
def run_groups(data: Path) -> AdapterResult:
    res = AdapterResult()
    sid = "parl_groups_register"
    pols = _pols(data)
    path = data / "parl_groups.json"
    doc = _load(path)
    for g in doc["groups"]:
        name = (g["name"] or "").strip()
        if not name:
            res.skip("group without name")
            continue
        gnode = ObservedNode(
            type=NodeType.PARLIAMENTARY_GROUP, label=name,
            attributes=_attrs(name_fr=g["name_fr"], kind=g["kind"], as_of=doc["as_of"]),
        )
        _emit_entity(
            res, source_id=sid, method=_RULE, path=path, record_id=f"groups/{name}", node=gnode,
            validity=ValidityPeriod(valid_from=_d(g["constituted"])),
        )
        members: dict[str, tuple[ObservedNode, dict[str, str]]] = {}
        for m in g["members"]:
            p = pols.by_name(m["name"], "last_first", council=m["council"], canton=m["canton"])
            members[p.source_key or p.label] = (p, _attrs(faction=m["faction"], as_of=doc["as_of"]))
        for pr in g["presidents"]:
            p = pols.by_name(pr["name"], "first_last")
            key = p.source_key or p.label
            _, a = members.get(key, (p, _attrs(as_of=doc["as_of"])))
            members[key] = (p, {**a, "role": pr["role"]})
        for key, (p, a) in members.items():
            _emit_edge(
                res, source_id=sid, method=_RULE, path=path, record_id=f"groups/{name}/{key}",
                predicate=Predicate.MEMBER_OF, subject=p, obj=gnode, attributes=a,
            )
        sec = g.get("secretariat") or {}
        host = (sec.get("host_organisation") or "").strip()
        if host:
            _emit_edge(
                res, source_id=sid, method=_RULE, path=path, record_id=f"groups/{name}/secretariat",
                predicate=Predicate.PROVIDES_SECRETARIAT,
                subject=ObservedNode(
                    type=NodeType.ORGANIZATION, label=host,
                    attributes=_attrs(email_domain=sec.get("email_domain")),
                ),
                obj=gnode, attributes=_attrs(as_of=doc["as_of"]),
            )
        else:
            res.skip("group secretariat without host organisation")
    return res


# ----------------------------------------------------------------------------- access passes
def run_access(data: Path) -> AdapterResult:
    res = AdapterResult()
    pols = _pols(data)
    former = _former(data)
    # Current PDF register ------------------------------------------------------------
    sid = "parl_access_register"
    path = data / "badges.json"
    doc = _load(path)
    reg = _d(doc["register_date"])
    for m in doc["members"]:
        counts: dict[str, int] = {}
        for b in m["badges"]:
            if b["type"] != "interest_representative" or not (b.get("employer") or "").strip():
                res.skip(
                    "badge without represented organisation "
                    f"({b['type']}): not an access-sponsorship edge"
                )
                continue
            emp = b["employer"].strip()
            counts[emp] = counts.get(emp, 0) + 1
        mp = pols.by_name(m["member"], "last_first", canton=m["canton"], faction=m["faction"])
        for emp, n in counts.items():
            _emit_edge(
                res, source_id=sid, method=_RULE, path=path,
                record_id=f"badges/{m['member']}|{emp}",
                predicate=Predicate.SPONSORS_ACCESS_FOR, subject=mp,
                obj=ObservedNode(type=NodeType.ORGANIZATION, label=emp),
                attributes=_attrs(badge_count=n, register_date=reg, chamber=doc["chamber"]),
            )
    # Wayback history -----------------------------------------------------------------
    sid = "internet_archive"
    path = data / "badge_history.json"
    for r in _load(path)["relationships"]:
        emp = (r["employer"] or "").strip()
        if not emp:
            res.skip("history relationship without employer")
            continue
        v = _validity(r["first"], r["last"])
        if v is None:
            res.skip("history relationship with inverted capture dates")
            continue
        mp = pols.by_name(r["member"], "last_first", faction=r["faction"])
        if former is not None and not mp.source_key:
            anchored, reason = former.anchor(r["member"], v.valid_from, v.valid_to)
            if anchored is not None:
                mp = anchored
            else:
                res.skip(f"history sponsor stays label-only: {reason}")
        _emit_edge(
            res, source_id=sid, method=_RULE, path=path,
            record_id=f"badge_history/{r['member']}|{emp}",
            predicate=Predicate.SPONSORS_ACCESS_FOR, subject=mp,
            obj=ObservedNode(type=NodeType.ORGANIZATION, label=emp), validity=v,
            attributes=_attrs(
                snapshots=r["snapshots"],
                validity_basis="first/last Wayback capture listing the pair",
            ),
        )
    return res


# ----------------------------------------------------------------------------- cantonal
_GOVERNING = re.compile(
    r"vorstand|verwaltung|stiftungsrat|^vr\b|^sr/|präsid|^p$|^vp$|^co-p|geschäft|direktor|"
    r"kassier|vorsitz|bankrat|^a/p|^a/vp|^e-vr",
    re.I,
)
_PLAIN_MEMBER = {"mitglied", "m", "a/m"}


def cantonal_predicate(canton: str, category: str, role: str) -> tuple[Predicate, NodeType]:
    cat = category or ""
    if canton == "BS":
        if cat == "staatliche Kommission":
            return Predicate.HAS_MANDATE_IN, NodeType.AGENCY
        r = (role or "").strip()
        if _GOVERNING.search(r):
            return Predicate.BOARD_MEMBER_OF, NodeType.ORGANIZATION
        if r.casefold() in _PLAIN_MEMBER:
            return Predicate.MEMBER_OF, NodeType.ORGANIZATION
        return Predicate.HAS_MANDATE_IN, NodeType.ORGANIZATION
    if canton == "BL":
        if cat.startswith("Berufliche"):
            return Predicate.EMPLOYED_BY, NodeType.ORGANIZATION
        if cat.startswith("Mitgliedschaft in Leitungs") or cat.startswith("Mitgliedschaft in leitenden"):
            return Predicate.BOARD_MEMBER_OF, NodeType.ORGANIZATION
        return Predicate.HAS_MANDATE_IN, NodeType.ORGANIZATION
    return Predicate.HAS_MANDATE_IN, NodeType.ORGANIZATION


def run_cantonal(data: Path) -> AdapterResult:
    res = AdapterResult()
    sid = "cantonal_interest_registers"
    path = data / "cantonal_interests.json"
    for i, d in enumerate(_load(path)["declarations"]):
        org = (d["interest"] or "").strip()
        member = (d["member"] or "").strip()
        if not org or not member:
            res.skip("cantonal declaration without member or interest")
            continue
        v = _validity(d["start"], d["end"])
        if v is None:
            res.skip("cantonal declaration with inverted dates")
            continue
        pred, otype = cantonal_predicate(d["canton"], d["category"], d["role"])
        person = ObservedNode(
            type=NodeType.PERSON, label=member,
            attributes=_attrs(canton=d["canton"], parliament=d["parliament"], party=d["party"]),
        )
        _emit_edge(
            res, source_id=sid, method=_API, path=path,
            record_id=f"cantonal/{d['canton']}/{member}|{org}|{d['role']}|{d['category']}|{i}",
            predicate=pred, subject=person,
            obj=ObservedNode(type=otype, label=org),
            validity=v, attributes=_attrs(role=d["role"], category=d["category"]),
        )
    return res


# ----------------------------------------------------------------------------- registry
register(Adapter("parliament_members", ("politicians.json",), run_members))
register(
    Adapter(
        "parliament_committees",
        ("committees.json", "committee_memberships.json", "person_committee_history.json", "politicians.json"),
        run_committees,
    )
)
register(Adapter("parliament_factions", ("person_party_history.json", "politicians.json"), run_factions))
register(Adapter("parliament_former_members", ("former_members.json",), run_former_members))
register(Adapter("parliament_interests", ("person_interest.json",), run_interests))
register(Adapter("parliament_mandates", ("mandates.json", "politicians.json"), run_mandates))
register(Adapter("parliament_occupations", ("occupations.json", "politicians.json"), run_occupations))
register(Adapter("parl_groups", ("parl_groups.json", "politicians.json"), run_groups))
register(Adapter("parl_access", ("badges.json", "badge_history.json", "politicians.json"), run_access))
register(Adapter("cantonal_interests", ("cantonal_interests.json",), run_cantonal))
