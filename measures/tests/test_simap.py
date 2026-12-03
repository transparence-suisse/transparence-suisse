import json

import pytest

from st_measures import procurement as P
from st_measures import simap as S


@pytest.fixture(scope="module")
def m():
    return S.run()[0]


def test_validates_and_names_claim(m):
    m.validate()
    c = m.claims_tested[0]
    assert c.verdict in {"supported", "not supported", "inconclusive"}
    assert c.source.startswith("https://")
    assert m.base_rate["claim_refuted_or_tested"]


def test_federal_base_comes_from_the_federal_measurement(m):
    fed = P.direct_awards(P.load()).results["federal_pooled"]
    assert m.results["federal_base"]["share_count"] == fed["share_count"]
    assert m.base_rate["federal_pooled_share_value"] == fed["share_value"]


def test_numbers_reproduce_from_the_file(m):
    awards = S.read_doc()["awards"]
    r = m.results["pooled_cantons_and_municipalities"]
    assert r["notices"] == len(awards) == m.coverage["records"]
    assert r["direct"] == sum(1 for a in awards if a["procedure"] == "direct")
    assert sum(m.coverage["by_level"].values()) == len(awards)
    assert sum(m.coverage["by_canton"].values()) == len(awards)
    stated = sum(1 for a in awards if a["procedure"] == "direct" and a["ground_stated"])
    assert r["direct_with_legal_ground"] == stated


def test_level_rows_sum_to_pooled(m):
    lv = m.results["by_level"]
    assert sum(r["notices"] for r in lv.values()) == m.results["pooled_cantons_and_municipalities"]["notices"]
    assert sum(r["direct"] for r in lv.values()) == m.results["pooled_cantons_and_municipalities"]["direct"]


def test_no_person_or_supplier_named(m):
    blob = json.dumps({"r": m.results, "c": m.coverage}, ensure_ascii=False)
    awards = S.read_doc()["awards"]
    names = {s["name"] for a in awards for s in a["suppliers"] if s["name"]}
    assert not any(n in blob for n in list(names)[:500] if len(n) > 8)
    assert "contactPerson" not in blob


def test_synthetic_shares():
    def a(proc, val, ground=None):
        return {"procedure": proc, "value_chf": val, "ground_stated": ground}

    r = S._row([a("direct", 100, True), a("direct", 300, False), a("open", 600), a("open", None)])
    assert r["share_count"] == 0.5 and r["notices_with_value"] == 3
    assert r["share_value"] == 0.4 and r["share_ground_stated"] == 0.5


def test_wilson_and_newcombe():
    lo, hi = S.wilson(50, 100)
    assert 0.40 < lo < 0.41 and 0.59 < hi < 0.60
    assert S.wilson(0, 0) is None
    d = S.newcombe_diff(10, 100, 10, 100)
    assert d["diff"] == 0 and d["ci_low"] < 0 < d["ci_high"]
    assert S.newcombe_diff(10, 100, 50, 100)["ci_low"] > 0


def _arch(proc, val, detail=True, year="2022", canton="AG", level="cantonal", pub=None):
    return {"procedure": proc, "value_chf": val, "detail": detail, "published": pub or f"{year}-05-01", "canton": canton, "level": level}


def test_value_share_estimate_comes_from_the_detailed_sample():
    rs = [_arch("direct", 100), _arch("open", 300), _arch("open", 600), _arch("open", None, detail=False)] * 5
    e = S._value_share_estimate(rs, 1)
    assert e["share_value_estimate"] == round(100 / 1000, 4)
    assert e["sample_valued"] == 15 and e["ci_low"] <= e["share_value_estimate"] <= e["ci_high"]
    assert S._value_share_estimate([_arch("open", 5)], 1)["share_value_estimate"] is None


def test_timeseries_ivoeb_split_and_no_names():
    arch = {"window": {"from": "2021-01-01", "until": "2024-06-30"}, "sample_modulus": 10, "awards": (
        [_arch("direct", 10, pub="2021-03-01")] * 2 + [_arch("open", 10, pub="2021-03-02")] * 8
        + [_arch("direct", 10, pub="2021-09-01")] * 5 + [_arch("open", 10, pub="2021-09-02")] * 5
        + [_arch("open", 10, canton="BE", pub="2021-03-01")] * 10)}
    plat = [{"procedure": "direct", "value_chf": 1, "published": "2025-01-01", "level": "cantonal", "ground_stated": True}]
    m = S.timeseries(arch, plat)
    m.validate()
    ag = next(x for x in m.results["ivoeb_2019_by_canton"] if x["canton"] == "AG")
    assert ag["before"] == {"notices": 10, "direct": 2, "share_count": 0.2}
    assert ag["after"]["share_count"] == 0.5 and ag["change"]["diff"] == 0.3
    assert any(r["source"] == "platform" and r["year"] == 2025 for r in m.results["by_year_and_level"])
    assert m.claims_tested[0].verdict == "inconclusive"


def test_archive_file_if_present_matches_measure():
    a = S.read_archive()
    if a is None:
        pytest.skip("archive file not present")
    ms = S.run()
    assert [x.name for x in ms] == ["simap_direct_awards", "simap_direct_awards_timeseries"]
    ts = ms[1]
    assert ts.coverage["archive_records"] == len(a["awards"])
    pooled = ts.results["archive_pooled"]
    assert pooled["direct"] == sum(1 for r in a["awards"] if r["procedure"] == "direct")
    assert all(r["published"] <= a["window"]["until"] for r in a["awards"])
    blob = json.dumps(ts.results, ensure_ascii=False)
    names = {s["name"] for r in a["awards"] for s in r["suppliers"] if s["name"]}
    assert not any(n in blob for n in names if len(n) > 8)
