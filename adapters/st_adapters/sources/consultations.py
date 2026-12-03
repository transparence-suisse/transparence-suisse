"""Consultations (Vernehmlassungen): Fedlex 1992-present, Federal Archives 1960-1991.

Inputs (harvest/public/data): consultations.json, participation.json, respondents.json,
historic_consultations.json. longrun_consultations.json and consultation_structure.json
carry only aggregates derived from the files above, so they add no records and are not read.

Mapping
- Consultation -> CONSULTATION entity keyed by its Fedlex URI (scheme ``fedlex/consultation``)
  or, for 1960-1991, the archive row id (scheme ``bundesarchiv/vernehmlassung``).
  Validity = the consultation window; dates are only set when the file carries them.
- Consultation -ISSUED_BY-> AGENCY (Bundesrat, department, office ...; names as in the file).
  Archive rows that list several departments yield one edge each.
- Organisation -INVITED_TO-> consultation (participation.json) and
  Organisation -RESPONDED_TO-> consultation (respondents.json). Cantons -> AGENCY
  (kind=canton), parties -> PARTY, everything else -> ORGANIZATION with the file's category
  in ``category``. Names are kept exactly as the file normalised them; no fuzzy matching.

Caveats carried from the input files (these two files were extracted from Fedlex PDF text
layers, not from structured data; they are NOT reproducible from published structured data):
- participation.json: "Extraction reads the left-hand column of a two-column PDF layout;
  organisation names running unusually wide can be truncated or merged." Only the German
  line of multilingual entries is kept, so French/Italian-first entries may carry the other
  name. It is the INVITATION list, not who responded. Only a SAMPLE (250) of the most recent
  lists. Category 4 ("national economic umbrella bodies") covers employer federations AND
  trade unions; invitation in a statutory capacity is a legal entitlement, not influence.
- respondents.json: only 73 of 150 examined reports had a parsable respondent list; names
  listed in prose or other layouts are missed; German part of names only; responding is not
  influence; a SAMPLE of recent reports.
- historic_consultations.json: Federal Archives metadata, no participants; dates as recorded;
  the three-month rule did not exist before 2005.
Because of these, extraction is RULE_BASED over PDF text and confidence is the prior x 0.8.
Heading fragments that the extractor mistook for names are skipped with a reason.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from sl_provenance import EntityObservation, Observation, ObservedNode, base_confidence, get_source
from sl_provenance.methods import ExtractionMethod
from sl_schema import NodeType, Predicate, ValidityPeriod
from sl_schema.vocab import validate_edge_types

from st_adapters.base import Adapter, AdapterResult, doc_for_file, register

FEDLEX = "fedlex"
ARCHIVES = "federal_archives_consultations"
SCHEME_FEDLEX = "fedlex/consultation"
SCHEME_ARCHIVE = "bundesarchiv/vernehmlassung"
PDF_CONFIDENCE_FACTOR = 0.8  # file caveats: truncated/merged names, sampled lists


def _conf(source_id: str, method: ExtractionMethod, factor: float = 1.0) -> float:
    return round(base_confidence(get_source(source_id), method) * factor, 4)


def _load(data_dir: Path, name: str) -> tuple[Path, object]:
    path = data_dir / name
    return path, json.loads(path.read_text(encoding="utf-8"))


def _parse_date(value: object) -> date | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _validity(start: object, end: object, res: AdapterResult) -> ValidityPeriod:
    a, b = _parse_date(start), _parse_date(end)
    if a and b and a > b:
        res.skip("window_end_before_start_validity_omitted")
        return ValidityPeriod()
    return ValidityPeriod(valid_from=a, valid_to=b)


def _consultation_node(scheme: str, key: str, label: str, attrs: dict[str, str] | None = None):
    return ObservedNode(
        type=NodeType.CONSULTATION,
        label=label,
        source_key=key,
        source_key_scheme=scheme,
        attributes=attrs or {},
    )


def _edge(res, *, source_id, doc, predicate, subject, obj, validity, method, conf, raw=None):
    validate_edge_types(predicate, subject.type, obj.type)
    res.observations.append(
        Observation(
            source_id=source_id,
            document=doc,
            predicate=predicate,
            subject=subject,
            object=obj,
            validity=validity,
            extraction_method=method,
            confidence=conf,
            raw=raw or {},
        )
    )


# ---------------------------------------------------------------- Fedlex 1992-present


def _run_fedlex(data_dir: Path) -> AdapterResult:
    res = AdapterResult()
    path, rows = _load(data_dir, "consultations.json")
    method = ExtractionMethod.API_STRUCTURED
    conf = _conf(FEDLEX, method)
    for row in rows:
        uri, title = row.get("uri"), row.get("title_de")
        if not uri:
            res.skip("consultation_without_uri")
            continue
        if not title:
            res.skip("consultation_without_title")
            continue
        attrs = {"title": title}
        if row.get("start"):
            attrs["opened"] = row["start"]
        if row.get("end"):
            attrs["closed"] = row["end"]
        if row.get("duration_days") is not None:
            attrs["window_days"] = str(row["duration_days"])
        if row.get("status"):
            attrs["status"] = row["status"]
        if row.get("acts"):
            attrs["linked_acts"] = " | ".join(row["acts"])
        node = _consultation_node(SCHEME_FEDLEX, uri, title, attrs)
        doc = doc_for_file(FEDLEX, path, row.get("event_id") or uri)
        validity = _validity(row.get("start"), row.get("end"), res)
        res.entities.append(
            EntityObservation(
                source_id=FEDLEX, document=doc, node=node, validity=validity,
                extraction_method=method, confidence=conf,
            )
        )
        if not row.get("institutions"):
            res.skip("consultation_without_institution_edge")
        for inst in row.get("institutions") or []:
            agency = ObservedNode(type=NodeType.AGENCY, label=inst)
            _edge(res, source_id=FEDLEX, doc=doc, predicate=Predicate.ISSUED_BY,
                  subject=node, obj=agency, validity=validity, method=method, conf=conf)
    return res


# ------------------------------------------------- participation / respondents (PDF)

_PART_CATEGORY = {
    1: ("canton", "cantons"),
    2: ("party", "parties"),
    3: (None, "municipal umbrella bodies"),
    4: (None, "national economic umbrella bodies"),
    5: (None, "other interested circles (discretionary)"),
}
_RESP_CATEGORY = {"cantons": "canton", "parties": "party"}
_HEADER_START = (
    "représentés", "associations", "l'économie", "de l'économie", "à l'assemblée", "des ",
    "organizzazioni", "partiti", "i partiti", "les partis", "organisations",
)
_HEADING_DE = ("Organisationen ", "Weitere Adressaten", "Berggebiete", "Kantonale Konferenzen")


def _is_heading_fragment(name: str) -> bool:
    low = name.strip().lower()
    if not low:
        return True
    if name[:1].islower() and (" / " in name or low.startswith(_HEADER_START)):
        return True
    segs = name.split(" / ")
    if len(segs) >= 3:  # trilingual DE / FR / IT section heading
        return True
    if len(segs) == 2 and (
        segs[1][:1].islower()
        or segs[0].endswith("wirtschaft")
        or segs[0].startswith(_HEADING_DE)
    ):
        return True
    return False


def _org_node(name: str, kind: str | None, category: str, extra: dict[str, str] | None = None):
    attrs = {"category": category, **(extra or {})}
    if kind == "canton":
        return ObservedNode(type=NodeType.AGENCY, label=name, attributes={**attrs, "kind": "canton"})
    if kind == "party":
        return ObservedNode(type=NodeType.PARTY, label=name, attributes=attrs)
    return ObservedNode(type=NodeType.ORGANIZATION, label=name, attributes=attrs)


def _titles(data_dir: Path) -> dict[str, str]:
    _, rows = _load(data_dir, "consultations.json")
    return {r["uri"]: r["title_de"] for r in rows if r.get("uri") and r.get("title_de")}


def _run_lists(data_dir: Path, filename: str, predicate: Predicate) -> AdapterResult:
    res = AdapterResult()
    path, payload = _load(data_dir, filename)
    titles = _titles(data_dir)
    method = ExtractionMethod.RULE_BASED
    conf = _conf(FEDLEX, method, PDF_CONFIDENCE_FACTOR)
    invited = predicate is Predicate.INVITED_TO
    url_field = "url" if invited else "report_url"
    for row in payload["per_consultation"]:
        uri = row.get("consultation")
        if not uri:
            res.skip("list_without_consultation_uri")
            continue
        title = titles.get(uri) or row.get("title")
        if not title:
            res.skip("consultation_not_in_consultations_json")
            continue
        cnode = _consultation_node(SCHEME_FEDLEX, uri, title)
        doc = doc_for_file(FEDLEX, path, uri)
        validity = ValidityPeriod()
        seen: set[tuple[str, str]] = set()
        for n in row.get("names") or []:
            name = (n.get("name") or "").strip()
            if _is_heading_fragment(name):
                res.skip("heading_fragment_not_an_organisation")
                continue
            if invited:
                kind, category = _PART_CATEGORY.get(n.get("category"), (None, None))
                if category is None:
                    res.skip("unknown_statutory_category")
                    continue
                extra = {"statutory_category": str(n["category"])}
            else:
                category = n.get("category") or "unclassified"
                kind = _RESP_CATEGORY.get(category)
                extra = {"abbreviation": n["abbreviation"]} if n.get("abbreviation") else {}
            if (name, category) in seen:
                res.skip("duplicate_name_in_same_list")
                continue
            seen.add((name, category))
            org = _org_node(name, kind, category, extra)
            _edge(res, source_id=FEDLEX, doc=doc, predicate=predicate, subject=org, obj=cnode,
                  validity=validity, method=method, conf=conf,
                  raw={"pdf": str(row.get(url_field) or "")})
    return res


def _run_participation(data_dir: Path) -> AdapterResult:
    return _run_lists(data_dir, "participation.json", Predicate.INVITED_TO)


def _run_respondents(data_dir: Path) -> AdapterResult:
    return _run_lists(data_dir, "respondents.json", Predicate.RESPONDED_TO)


# ---------------------------------------------------------------- Archives 1960-1991

_DEPT_SPLIT = re.compile(r"\s*/\s*|\s+(?=Eidg\w*\s)")


def _run_historic(data_dir: Path) -> AdapterResult:
    res = AdapterResult()
    path, payload = _load(data_dir, "historic_consultations.json")
    method = ExtractionMethod.API_STRUCTURED
    conf = _conf(ARCHIVES, method)
    for row in payload["consultations"]:
        rid, title = row.get("id"), row.get("title")
        if not rid or not title:
            res.skip("historic_row_without_id_or_title")
            continue
        attrs = {"title": title}
        for src, dst in (("type", "type"), ("year", "year"), ("start", "opened"), ("end", "closed"),
                         ("duration_days", "window_days"), ("addressees", "addressees"),
                         ("bbl_reference", "bbl_reference")):
            if row.get(src) is not None:
                attrs[dst] = str(row[src])
        node = _consultation_node(SCHEME_ARCHIVE, str(rid), title, attrs)
        doc = doc_for_file(ARCHIVES, path, str(rid))
        validity = _validity(row.get("start"), row.get("end"), res)
        res.entities.append(
            EntityObservation(
                source_id=ARCHIVES, document=doc, node=node, validity=validity,
                extraction_method=method, confidence=conf,
            )
        )
        issuers: list[tuple[str, dict[str, str]]] = []
        dept = (row.get("department") or "").strip()
        abbrs = [a for a in (row.get("department_abbr") or "").split("\n") if a]
        parts = [p for p in _DEPT_SPLIT.split(dept) if p]
        for i, p in enumerate(parts):
            a = {"kind": "department"}
            if len(abbrs) == len(parts):
                a["abbreviation"] = abbrs[i]
            issuers.append((p, a))
        if row.get("office"):
            issuers.append((row["office"].strip(), {"kind": "office"}))
        if not issuers:
            res.skip("historic_row_without_issuer")
        for label, a in issuers:
            agency = ObservedNode(type=NodeType.AGENCY, label=label, attributes=a)
            _edge(res, source_id=ARCHIVES, doc=doc, predicate=Predicate.ISSUED_BY,
                  subject=node, obj=agency, validity=validity, method=method, conf=conf)
    return res


register(Adapter("fedlex_consultations", ("consultations.json",), _run_fedlex))
register(Adapter("consultation_participation",
                 ("participation.json", "consultations.json"), _run_participation))
register(Adapter("consultation_respondents",
                 ("respondents.json", "consultations.json"), _run_respondents))
register(Adapter("historic_consultations", ("historic_consultations.json",), _run_historic))
