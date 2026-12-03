"""Federal subsidies (EFV): aggregate expenditure only.

``efv_subsidies`` (subsidies.json)

The file holds the federal budget by type of expenditure and by task area. It names no recipient,
and the vocabulary has no predicate for "organisation received a subsidy" (only RECEIVED_CONTRACT,
which is procurement). So no edge is emitted. The adapter emits one ``AGENCY`` entity for the
Confederation as payer, carrying the latest accounts-year totals as attributes, and reports every
recipient-level fact it could not model in ``skipped``. The loader functions below give the
measurement a typed view of the aggregate rows.

If recipient-level organisation data is ever published, the vocabulary would need a predicate such as
``RECEIVED_SUBSIDY`` (ORG_TYPES -> AGENCY, with amount_chf / year / credit attributes). Natural persons
and sole proprietorships stay out regardless (base.py rule, SuG recipients like farms).
"""

from __future__ import annotations

import json
from pathlib import Path

from sl_provenance import (
    EntityObservation,
    ExtractionMethod,
    ObservedNode,
    base_confidence,
    get_source,
)
from sl_schema import NodeType

from st_adapters.base import Adapter, AdapterResult, doc_for_file, register

SUBSIDIES = "subsidies.json"
SOURCE = "efv_subsidies"
METHOD = ExtractionMethod.API_STRUCTURED
PAYER = "Schweizerische Eidgenossenschaft (Bund)"

TRANSFERS = "Ausgaben nach Art > Laufende Ausgaben > Transferausgaben"
OLD_TRANSFERS = "Ordentliche Ausgaben > Transferausgaben"
THIRD_PARTIES_OLD = OLD_TRANSFERS + " > Beiträge an Dritte"
THIRD_PARTIES_NEW = TRANSFERS + " > Dritte"


def load(data_dir: Path) -> dict:
    return json.loads((data_dir / SUBSIDIES).read_text(encoding="utf-8"))


def series(rows: list[dict], path: str, stages: tuple[str, ...] = ("actual",)) -> dict[int, int]:
    """year -> CHF for one exact path, restricted to the given stages."""
    return {r["year"]: r["chf"] for r in rows if r["path"] == path and r["stage"] in stages}


def run_subsidies(data_dir: Path) -> AdapterResult:
    path = data_dir / SUBSIDIES
    doc = load(data_dir)
    res = AdapterResult()
    conf = base_confidence(get_source(SOURCE), METHOD)
    last = doc["coverage"]["last_year_treated_as_actual"]
    total = series(doc["expenditure_by_type"], "Ausgaben nach Art")
    transfers = series(doc["expenditure_by_type"], TRANSFERS)
    attrs = {"level": "federal", "stage_year": str(last)}
    if last in total:
        attrs["expenditure_chf"] = str(total[last])
    if last in transfers:
        attrs["transfer_expenditure_chf"] = str(transfers[last])
    payer = ObservedNode(type=NodeType.AGENCY, label=PAYER, attributes=attrs)
    res.entities.append(
        EntityObservation(
            source_id=SOURCE,
            document=doc_for_file(SOURCE, path, f"payer/{last}"),
            node=payer,
            extraction_method=METHOD,
            confidence=conf,
        )
    )
    n_rows = len(doc["expenditure_by_type"]) + len(doc["expenditure_by_type_until_2022"]) + len(
        doc["expenditure_by_task_area"]
    )
    # Every aggregate row is a measurement input, not an edge: count them so nothing is silent.
    res.skipped["aggregate_row_no_recipient_no_predicate"] += n_rows
    if not doc["recipient_level"]["available"]:
        res.skipped["recipient_level_data_not_published"] += 1
    return res


register(Adapter(SOURCE, (SUBSIDIES,), run_subsidies))
