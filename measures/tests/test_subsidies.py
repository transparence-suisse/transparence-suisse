import json

import pytest

from st_measures import subsidies as S


@pytest.fixture(scope="module")
def m():
    (x,) = S.run()
    return x


def test_validates_and_names_claim(m):
    m.validate()
    assert m.claims_tested[0].verdict == "inconclusive"
    assert "efk.admin.ch" in m.claims_tested[0].source
    assert m.base_rate["refutes"]


def test_denominators_reproduce_from_file(m):
    d = m.results["denominators"]
    assert d["2009"]["reproduces"] and d["2023"]["reproduces"]
    doc = json.loads(S.DATA.read_text(encoding="utf-8"))
    tot = {r["year"]: r["chf"] for r in doc["expenditure_by_task_area"] if r["path"] == S.TASK_TOTAL}
    assert d["2023"]["file_total_chf"] == tot[2023]


def test_no_splice_across_models(m):
    assert m.results["proxy_old_model"]["years"][1] == 2022
    assert m.results["proxy_new_model"]["years"][0] == 2023


def test_no_recipient_named(m):
    assert m.coverage["named_subsidy_recipients_in_file"] == 0
    assert m.coverage["recipient_level"]["available"] is False


def test_base_rate_windows(m):
    b = m.base_rate
    assert b["windows"] == 20
    lo, med, hi = b["change_pp_min_median_max"]
    assert lo <= med <= hi
