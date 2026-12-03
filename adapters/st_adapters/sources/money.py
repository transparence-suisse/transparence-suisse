"""Money flows: federal procurement (BKB) and political-finance disclosures (EFK).

``bkb_procurement``  (procurement.json)
    supplier --RECEIVED_CONTRACT--> contract --AWARDED_BY--> federal unit (AGENCY)
``efk_political_finance`` (finance_disclosures.json)
    donor --CONTRIBUTED_TO--> party (PARTY) | campaign committee (CAMPAIGN)

Neither file carries a register UID, so no ``source_key`` is set; resolution to Zefix happens
later on labels. Natural-person donors are kept only under the file's own pseudonym
(``individual:<hash>``). They are never PERSON nodes (base.py rule); they are typed
PSEUDONYMOUS_DONOR with ``pseudonymous=true``. No place is recorded for them.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

from sl_provenance import (
    EntityObservation,
    ExtractionMethod,
    Observation,
    ObservedNode,
    base_confidence,
    get_source,
)
from sl_schema import NodeType, Predicate, ValidityPeriod

from st_adapters.base import Adapter, AdapterResult, doc_for_file, register

PROCUREMENT = "procurement.json"
FINANCE = "finance_disclosures.json"
METHOD = ExtractionMethod.API_STRUCTURED

_FOUNDATION = re.compile(r"\b\w*(stiftung|fondation|fondazione|fundaziun)\b", re.I)
_ASSOCIATION = re.compile(
    r"\b\w*(verein|verband|vereinigung|association|associazione|f[eé]d[eé]ration|federazione)\b",
    re.I,
)
_COMPANY = re.compile(
    r"\b(ag|gmbh|sa|sarl|sàrl|sagl|ltd|inc|llc|plc|kg|ohg|se|nv|bv|spa|co|corp|"
    r"corporation|limited|aktiengesellschaft|genossenschaft)\b",
    re.I,
)


def classify_by_legal_form(name: str) -> tuple[NodeType | None, str]:
    """(type, rule) from legal-form wording in a name; (None, 'no_legal_form') if none."""
    if _FOUNDATION.search(name):
        return NodeType.FOUNDATION, "legal_form_wording:foundation"
    if _ASSOCIATION.search(name):
        return NodeType.ASSOCIATION, "legal_form_wording:association"
    if _COMPANY.search(name):
        return NodeType.COMPANY, "legal_form_wording:company"
    return None, "no_legal_form"


def _date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def _clean(attrs: dict[str, object]) -> dict[str, str]:
    return {k: str(v) for k, v in attrs.items() if v not in (None, "")}


class _Emitter:
    """Collects entities (once per node) and observations for one source."""

    def __init__(self, source_id: str, path: Path, res: AdapterResult) -> None:
        self.source_id, self.path, self.res = source_id, path, res
        self.conf = base_confidence(get_source(source_id), METHOD)
        self._seen: set[tuple[NodeType, str]] = set()

    def entity(self, node: ObservedNode, record_id: str) -> None:
        key = (node.type, node.label.strip().casefold())
        if key in self._seen:
            return
        self._seen.add(key)
        self.res.entities.append(
            EntityObservation(
                source_id=self.source_id,
                document=doc_for_file(self.source_id, self.path, record_id),
                node=node,
                extraction_method=METHOD,
                confidence=self.conf,
            )
        )

    def edge(
        self,
        pred: Predicate,
        subj: ObservedNode,
        obj: ObservedNode,
        record_id: str,
        validity: ValidityPeriod,
        attributes: dict[str, str] | None = None,
    ) -> None:
        self.res.observations.append(
            Observation(
                source_id=self.source_id,
                document=doc_for_file(self.source_id, self.path, record_id),
                predicate=pred,
                subject=subj,
                object=obj,
                validity=validity,
                extraction_method=METHOD,
                confidence=self.conf,
                attributes=attributes or {},
            )
        )


# ---------------------------------------------------------------- procurement


def _agency(c: dict) -> ObservedNode | None:
    unit = (c.get("unit") or "").strip()
    dept = re.sub(r"\s*,\s*", ",", (c.get("department") or "").strip())
    if not unit and not dept:
        return None
    label = unit or dept
    if unit and dept and unit != dept:
        label = f"{unit} ({dept})"
    return ObservedNode(
        type=NodeType.AGENCY,
        label=label,
        attributes=_clean({"department": dept, "unit": unit, "level": "federal"}),
    )


def contract_hash(c: dict, agency: ObservedNode) -> str:
    """Order-independent content id over the fields that identify a contract."""
    parts = [
        c.get("year"), agency.label, (c.get("supplier") or "").strip(), c.get("value_chf"),
        c.get("from"), c.get("to"), c.get("procedure"), c.get("object"), c.get("publication"),
    ]
    raw = "\x1f".join("" if p is None else str(p).strip().casefold() for p in parts)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def run_procurement(data_dir: Path) -> AdapterResult:
    path = data_dir / PROCUREMENT
    contracts = json.loads(path.read_text(encoding="utf-8"))["contracts"]
    res = AdapterResult()
    em = _Emitter("bkb_procurement", path, res)
    seen: dict[str, int] = {}
    dup_total: dict[str, int] = {}
    for c in contracts:
        ag_ = _agency(c)
        if ((c.get("supplier") or "").strip() or c.get("supplier_withheld")) and ag_ is not None and c.get("value_chf") is not None:
            h = contract_hash(c, ag_)
            dup_total[h] = dup_total.get(h, 0) + 1
    for c in contracts:
        supplier = (c.get("supplier") or "").strip()
        withheld = bool(c.get("supplier_withheld"))
        if not supplier and not withheld:
            res.skip("no_supplier")
            continue
        value = c.get("value_chf")
        if value is None:
            res.skip("no_value_chf")
            continue
        agency = _agency(c)
        if agency is None:
            res.skip("no_awarding_unit")
            continue
        h = contract_hash(c, agency)
        n = seen[h] = seen.get(h, 0) + 1
        rid = f"contract/{h}" + (f"#{n}" if n > 1 else "")
        sup = None
        if supplier:
            ntype, rule = classify_by_legal_form(supplier)
            if ntype is None:
                ntype, rule = NodeType.COMPANY, "default_company_no_legal_form_evident"
            sup = ObservedNode(
                type=ntype,
                label=supplier,
                attributes={"type_inferred_from": rule},
            )
        year = c.get("year")
        contract = ObservedNode(
            type=NodeType.PROCUREMENT_CONTRACT,
            label=f"{supplier or 'supplier withheld'} / {c.get('object') or ''} / {year} / {rid}",
            attributes=_clean(
                {
                    "amount_chf": value,
                    "year": year,
                    "procedure": c.get("procedure"),
                    "awarding_department": agency.attributes.get("department"),
                    "awarding_unit": agency.attributes.get("unit"),
                    "description": c.get("object"),
                    "publication": c.get("publication"),
                    "supplier_zip": c.get("zip"),
                    "supplier_place": c.get("place"),
                    "identical_rows_in_file": dup_total[h] if dup_total[h] > 1 else None,
                }
            ),
        )
        vf, vt = _date(c.get("from")), _date(c.get("to"))
        try:
            validity = ValidityPeriod(valid_from=vf, valid_to=vt)
        except ValueError:
            validity = ValidityPeriod()
            res.skip("contract_dates_out_of_order_validity_omitted")
        em.entity(agency, f"unit/{agency.label}")
        em.entity(contract, rid)
        if sup is not None:
            em.entity(sup, f"supplier/{supplier}")
            em.edge(
                Predicate.RECEIVED_CONTRACT, sup, contract, rid, validity,
                _clean({"amount_chf": value, "year": year}),
            )
        # else: supplier withheld (natural person / no legal form): the contract and its awarding unit stay,
        # no supplier node, no RECEIVED_CONTRACT edge
        em.edge(Predicate.AWARDED_BY, contract, agency, rid, validity)
    return res


# -------------------------------------------------------------------- finance


def run_finance(data_dir: Path) -> AdapterResult:
    path = data_dir / FINANCE
    rows = json.loads(path.read_text(encoding="utf-8"))["donations"]
    res = AdapterResult()
    em = _Emitter("efk_political_finance", path, res)
    for i, d in enumerate(rows):
        rid = f"contribution/{i}"
        donor_label = (d.get("donor") or "").strip()
        actor = (d.get("actor") or "").strip()
        value = d.get("value_chf")
        register_ = d.get("register")
        if not donor_label:
            res.skip("no_donor")
            continue
        if not actor:
            res.skip("no_recipient")
            continue
        if value is None:
            res.skip("no_value_chf")
            continue
        if register_ not in ("party_financing", "campaign_financing"):
            res.skip(f"unknown_register:{register_}")
            continue
        if d.get("donor_type") == "natural":
            if not donor_label.startswith("individual:"):
                res.skip("natural_donor_without_pseudonym")  # never use a real name
                continue
            donor = ObservedNode(
                type=NodeType.PSEUDONYMOUS_DONOR,
                label=donor_label,
                attributes={"pseudonymous": "true", "donor_type": "natural"},
            )
        else:
            ntype, rule = classify_by_legal_form(donor_label)
            donor = ObservedNode(
                type=ntype or NodeType.ORGANIZATION,
                label=donor_label,
                attributes=_clean(
                    {"donor_type": "legal", "type_inferred_from": rule, "place": d.get("place")}
                ),
            )
        if register_ == "party_financing":
            recipient = ObservedNode(
                type=NodeType.PARTY, label=actor, attributes={"register": register_}
            )
        else:
            recipient = ObservedNode(
                type=NodeType.CAMPAIGN,
                label=actor,
                attributes=_clean(
                    {"register": register_, "actor_category": d.get("actor_category")}
                ),
            )
        when = _date(d.get("granted_on"))
        attrs = _clean(
            {
                "amount_chf": value,
                "date": d.get("granted_on"),
                "kind": register_,
                "contribution": d.get("contribution"),
                "service": d.get("service"),
                "campaign": d.get("campaign"),
                "campaign_id": d.get("campaign_id"),
                "position": d.get("position"),
                "form": d.get("form"),
            }
        )
        if donor.attributes.get("pseudonymous"):
            attrs["pseudonymous"] = "true"
        em.entity(donor, f"donor/{donor_label}")
        em.entity(recipient, f"recipient/{register_}/{actor}")
        em.edge(
            Predicate.CONTRIBUTED_TO, donor, recipient, rid,
            ValidityPeriod(valid_from=when, valid_to=when), attrs,
        )
    return res


register(Adapter("bkb_procurement", (PROCUREMENT,), run_procurement))
register(Adapter("efk_political_finance", (FINANCE,), run_finance))
