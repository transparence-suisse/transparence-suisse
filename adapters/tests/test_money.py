import json
import re

import pytest
from sl_schema import NodeType, Predicate, validate_edge_types

from st_adapters.base import HARVEST_DATA, REGISTRY
from st_adapters.cli import load_all
from st_adapters.sources.money import classify_by_legal_form

load_all()


def _slice_dir(tmp_path, fname, key, n):
    d = json.loads((HARVEST_DATA / fname).read_text(encoding="utf-8"))
    d[key] = d[key][:n]
    out = tmp_path / "data"
    out.mkdir(exist_ok=True)
    (out / fname).write_text(json.dumps(d), encoding="utf-8")
    return out, d[key]


def _check_edges(res):
    for o in res.observations:
        validate_edge_types(o.predicate, o.subject.type, o.object.type)


def test_registered():
    assert "bkb_procurement" in REGISTRY and "efk_political_finance" in REGISTRY


def test_classifier():
    assert classify_by_legal_form("Swisscom (Schweiz) AG")[0] is NodeType.COMPANY
    assert classify_by_legal_form("Stiftung Pro Helvetia")[0] is NodeType.FOUNDATION
    assert classify_by_legal_form("Schweizerischer Gewerbeverband")[0] is NodeType.ASSOCIATION
    assert classify_by_legal_form("US Army FMS")[0] is None


def test_procurement_slice(tmp_path):
    data, rows = _slice_dir(tmp_path, "procurement.json", "contracts", 1500)
    res = REGISTRY["bkb_procurement"].run(data)
    _check_edges(res)
    contracts = [e for e in res.entities if e.node.type is NodeType.PROCUREMENT_CONTRACT]
    assert len(contracts) + sum(res.skipped.values()) == len(rows)
    total = sum(float(e.node.attributes["amount_chf"]) for e in contracts)
    assert total == sum(r["value_chf"] for r in rows)
    rc = [o for o in res.observations if o.predicate is Predicate.RECEIVED_CONTRACT]
    ab = [o for o in res.observations if o.predicate is Predicate.AWARDED_BY]
    withheld = sum(1 for r in rows if r.get("supplier_withheld"))
    assert withheld > 0                       # natural-person suppliers carry no supplier node
    assert len(ab) == len(contracts)
    assert len(rc) == len(contracts) - withheld
    assert all(o.subject.attributes["type_inferred_from"] for o in rc)


def test_procurement_idempotent(tmp_path):
    data, _ = _slice_dir(tmp_path, "procurement.json", "contracts", 100)
    a = REGISTRY["bkb_procurement"].run(data)
    b = REGISTRY["bkb_procurement"].run(data)
    assert [o.content_key() for o in a.observations] == [o.content_key() for o in b.observations]
    assert [e.content_key() for e in a.entities] == [e.content_key() for e in b.entities]


def test_procurement_full_totals_reproduce_file_coverage():
    cov = json.loads((HARVEST_DATA / "procurement.json").read_text(encoding="utf-8"))["coverage"]
    res = REGISTRY["bkb_procurement"].run(HARVEST_DATA)
    _check_edges(res)
    contracts = [e for e in res.entities if e.node.type is NodeType.PROCUREMENT_CONTRACT]
    # contracts are kept; only a validity window whose end precedes its start is left out (6 in the 2025 list, GS-VBS)
    assert set(res.skipped) <= {"contract_dates_out_of_order_validity_omitted"}
    assert len(contracts) == cov["contracts"] > 30000  # 2021–2025 lists as of December 2026
    assert round(sum(float(e.node.attributes["amount_chf"]) for e in contracts)) == cov["total_chf"]


def test_finance_slice(tmp_path):
    data, rows = _slice_dir(tmp_path, "finance_disclosures.json", "donations", 400)
    res = REGISTRY["efk_political_finance"].run(data)
    _check_edges(res)
    obs = res.observations
    assert len(obs) + sum(res.skipped.values()) == len(rows)
    assert round(sum(float(o.attributes["amount_chf"]) for o in obs), 2) == round(
        sum(r["value_chf"] for r in rows), 2
    )
    assert {o.attributes["kind"] for o in obs} <= {"party_financing", "campaign_financing"}
    assert all(o.object.type in (NodeType.PARTY, NodeType.CAMPAIGN) for o in obs)


def test_finance_natural_donors_pseudonymous_only():
    res = REGISTRY["efk_political_finance"].run(HARVEST_DATA)
    nat = [o for o in res.observations if o.subject.attributes.get("donor_type") == "natural"]
    assert nat
    for o in nat:
        assert re.fullmatch(r"individual:[0-9a-f]{12}", o.subject.label)
        assert o.subject.attributes["pseudonymous"] == "true"
        assert o.attributes["pseudonymous"] == "true"
        assert o.subject.type is NodeType.PSEUDONYMOUS_DONOR
        assert o.subject.type not in (NodeType.PERSON, NodeType.ORGANIZATION)
        assert "place" not in o.subject.attributes
    assert not any(e.node.type is NodeType.PERSON for e in res.entities)


def test_finance_full_totals_reproduce_file_coverage():
    cov = json.loads(
        (HARVEST_DATA / "finance_disclosures.json").read_text(encoding="utf-8")
    )["coverage"]
    res = REGISTRY["efk_political_finance"].run(HARVEST_DATA)
    assert not res.skipped
    assert len(res.observations) == cov["disclosed_contributions"]
    total = sum(float(o.attributes["amount_chf"]) for o in res.observations)
    assert round(total) == cov["total_chf"]


@pytest.mark.parametrize("name", ["bkb_procurement", "efk_political_finance"])
def test_inputs_declared(name):
    assert REGISTRY[name].inputs


def test_contract_ids_unique_and_order_independent(tmp_path):
    import random

    d = json.loads((HARVEST_DATA / "procurement.json").read_text(encoding="utf-8"))
    rows = d["contracts"][:2000]
    ids = []
    for k, order in enumerate((rows, random.Random(1).sample(rows, len(rows)))):
        out = tmp_path / f"d{k}"
        out.mkdir()
        (out / "procurement.json").write_text(json.dumps({**d, "contracts": order}), encoding="utf-8")
        res = REGISTRY["bkb_procurement"].run(out)
        ids.append(
            [e.document.source_record_id for e in res.entities
             if e.node.type is NodeType.PROCUREMENT_CONTRACT]
        )
    assert len(set(ids[0])) == len(ids[0]) == len(rows)
    assert set(ids[0]) == set(ids[1])
    assert all(re.fullmatch(r"contract/[0-9a-f]{16}(#\d+)?", i) for i in ids[0])
