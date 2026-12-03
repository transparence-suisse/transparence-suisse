import json

from sl_schema import NodeType

from st_adapters.base import HARVEST_DATA, REGISTRY
from st_adapters.cli import load_all
from st_adapters.sources.subsidies import SUBSIDIES, series

load_all()


def test_registered_and_aggregate_only():
    res = REGISTRY["efv_subsidies"].run(HARVEST_DATA)
    assert res.observations == []  # no predicate fits recipients, and the file names none
    assert [e.node.type for e in res.entities] == [NodeType.AGENCY]
    assert res.skipped["recipient_level_data_not_published"] == 1
    assert res.skipped["aggregate_row_no_recipient_no_predicate"] > 0


def test_file_has_provenance_and_no_recipient_fields():
    doc = json.loads((HARVEST_DATA / SUBSIDIES).read_text(encoding="utf-8"))
    p = doc["provenance"][0]
    assert p["source_id"] == "efv_subsidies"
    assert len(p["sha256"]) == 64 and p["url"].startswith("https://") and p["retrieved_at"]
    assert doc["recipient_level"]["available"] is False
    keys = {k for r in doc["expenditure_by_type"] + doc["expenditure_by_task_area"] for k in r}
    assert keys == {"year", "stage", "level", "path", "chf"}


def test_payer_attributes_match_file():
    doc = json.loads((HARVEST_DATA / SUBSIDIES).read_text(encoding="utf-8"))
    res = REGISTRY["efv_subsidies"].run(HARVEST_DATA)
    last = doc["coverage"]["last_year_treated_as_actual"]
    total = series(doc["expenditure_by_type"], "Ausgaben nach Art")[last]
    assert res.entities[0].node.attributes["expenditure_chf"] == str(total)


def test_idempotent():
    a = REGISTRY["efv_subsidies"].run(HARVEST_DATA)
    b = REGISTRY["efv_subsidies"].run(HARVEST_DATA)
    assert [e.content_key() for e in a.entities] == [e.content_key() for e in b.entities]
