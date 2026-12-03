"""Cantonal and municipal procurement: award notices from simap.ch.

``simap``  (simap_awards.json)
    supplier --RECEIVED_CONTRACT--> contract --AWARDED_BY--> cantonal / communal authority (AGENCY)

Same shape as ``bkb_procurement``. The authority is the AGENCY; its canton and level
(cantonal, other_cantonal, communal, other_communal) are attributes. The file carries no
register UID, so no ``source_key`` is set; resolution to Zefix happens later on labels.

Suppliers the harvester could not identify as legal persons are never
named in the file, so they never become nodes: the contract and its AWARDED_BY edge are
kept (the award is public money), without a supplier edge.
"""

from __future__ import annotations

import re

import gzip
import json
from datetime import date
from pathlib import Path

from sl_provenance import ObservedNode
from sl_schema import NodeType, Predicate, ValidityPeriod

from st_adapters.base import Adapter, AdapterResult, register
from st_adapters.sources.money import _clean, _Emitter, classify_by_legal_form

AWARDS = "simap_awards.json.gz"
# Optional: notices from the platform before the 2024-07-01 relaunch (archive.simap.ch). Read when present;
# only records whose detail was read (detail = true) carry suppliers, the others are skipped as notices
# without a supplier.
ARCHIVE = "simap_awards_archive.json.gz"
URL = "https://www.simap.ch/de/project-detail/{}"
ARCHIVE_URL = "https://archive.simap.ch/detail/{}"


def read_doc(path: Path) -> dict:
    """The file is gzip-compressed JSON; a plain .json file is accepted for tests."""
    raw = path.read_bytes()
    return json.loads((gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8"))
SOURCE_ID = "simap"


def _day(s: str | None) -> date | None:
    try:
        return date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


# simap prints the procuring body's representative after it: "Gemeinde Wohlen (Publis AG)".
# Kept, that firm's name made the authority link to the firm as a supplier (adjudication.md).
_REPRESENTATIVE = re.compile(
    r"\s*\((?=[^()]*\b(?:AG|GmbH|SA|S\.A\.|Sàrl|Sagl|Srl|AMO|mandatée?|Partner)\b)[^()]*\)\s*$")


def authority_name(raw: str) -> str:
    name = (raw or "").strip()
    while True:
        cut = _REPRESENTATIVE.sub("", name).strip()
        if cut == name or not cut:
            return name
        name = cut


def _agency(a: dict) -> ObservedNode | None:
    name = authority_name(a.get("authority") or "")
    if not name:
        return None
    return ObservedNode(
        type=NodeType.AGENCY,
        label=f"{name} ({a['canton']})" if a.get("canton") else name,
        attributes=_clean({"level": a.get("level"), "canton": a.get("canton"), "name": name}),
    )


def run_simap(data_dir: Path) -> AdapterResult:
    path = data_dir / AWARDS
    batches = [(path, read_doc(path)["awards"], False)]
    if (data_dir / ARCHIVE).exists():
        batches.append((data_dir / ARCHIVE, read_doc(data_dir / ARCHIVE)["awards"], True))
    res = AdapterResult()
    for path, awards, archive in batches:
        _run_awards(path, awards, archive, res)
    return res


def _run_awards(path: Path, awards: list[dict], archive: bool, res: AdapterResult) -> None:
    em = _Emitter(SOURCE_ID, path, res)
    for a in awards:
        agency = _agency(a)
        if agency is None:
            res.skip("no_authority")
            continue
        if not a.get("suppliers"):
            res.skip("no_supplier_in_notice")
            continue
        when = _day(a.get("award_date")) or _day(a.get("published"))
        validity = ValidityPeriod(valid_from=when) if when else ValidityPeriod()
        for i, s in enumerate(a["suppliers"]):
            rid = f"notice/{a['id']}#{i}"
            name = (s.get("name") or "").strip() or None
            contract = ObservedNode(
                type=NodeType.PROCUREMENT_CONTRACT,
                label=f"simap {a.get('notice_number') or a['id']} / supplier {i + 1} / {rid}",
                attributes=_clean(
                    {
                        "amount_chf": s.get("value_chf"),
                        "year": (a.get("published") or "")[:4] or None,
                        "procedure": a.get("procedure"),
                        "awarding_unit": agency.attributes.get("name"),
                        "level": a.get("level"),
                        "canton": a.get("canton"),
                        "cpv": a.get("cpv"),
                        "legal_ground": a.get("legal_ground"),
                        "supplier_kind": s.get("kind"),
                        "supplier_canton": s.get("canton"),
                        "notice_url": (ARCHIVE_URL.format(a["id"]) if archive
                                       else URL.format(a["project_id"]) if a.get("project_id") else None),
                    }
                ),
            )
            em.entity(agency, f"authority/{agency.label}")
            em.entity(contract, rid)
            em.edge(Predicate.AWARDED_BY, contract, agency, rid, validity)
            if name is None:
                res.skip("supplier_not_named_not_identifiable_as_legal_person")
                continue
            ntype, rule = classify_by_legal_form(name)
            if ntype is None:
                ntype, rule = NodeType.COMPANY, "default_company_no_legal_form_evident"
            sup = ObservedNode(type=ntype, label=name, attributes={"type_inferred_from": rule})
            em.entity(sup, f"supplier/{name}")
            em.edge(
                Predicate.RECEIVED_CONTRACT, sup, contract, rid, validity,
                _clean({"amount_chf": s.get("value_chf")}),
            )


register(Adapter("simap", (AWARDS,), run_simap))
