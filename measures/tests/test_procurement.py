import json
import random

import pytest

from st_measures import procurement as P


@pytest.fixture(scope="module")
def ms():
    return {m.name: m for m in P.run()}


def _walk_strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from _walk_strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk_strings(v)


def test_three_measurements_validate(ms):
    assert set(ms) == {"procurement_direct_awards", "procurement_threshold_bunching",
                       "procurement_supplier_concentration"}
    for m in ms.values():
        m.validate()
        assert m.claims_tested and m.base_rate


def test_totals_reconcile_with_the_record_file(ms):
    """procurement.json ships everywhere (record layer); its coverage block is the reference."""
    cov = json.loads((P.FINDINGS.parent / "procurement.json").read_text())["coverage"]
    for m in ms.values():
        assert m.coverage["contracts"] == cov["contracts"]
        assert m.coverage["total_chf"] == cov["total_chf"]
        assert m.coverage["years"] == cov["years"]


def test_totals_reconcile_with_findings(ms):
    if not P.FINDINGS.exists():
        pytest.skip("procurement_findings.json is a local-only lead file (clean checkout)")
    cov = json.loads(P.FINDINGS.read_text())["coverage"]
    for m in ms.values():
        assert m.coverage["contracts"] == cov["contracts"]
        assert m.coverage["total_chf"] == cov["total_chf"]
        assert m.coverage["years"] == cov["years"]
    pooled = ms["procurement_direct_awards"].results["federal_pooled"]
    assert pooled["direct_awards"] == cov["procedures"]["Freihändiges Verfahren"]
    assert pooled["direct_chf"] == cov["direct_award_chf"]
    assert round(pooled["share_count"], 3) == cov["direct_award_share_by_count"]  # the file keeps three decimals
    assert round(pooled["share_value"], 3) == cov["direct_award_share_by_value"]


def test_direct_awards_base_rate_and_verdict(ms):
    m = ms["procurement_direct_awards"]
    q = m.base_rate["unit_share_by_count_quantiles"]
    assert q["p25"] <= q["p50"] <= q["p75"]
    assert m.claims_tested[0].verdict == "inconclusive"
    assert any("Art. 21" in c and "exception ground" in c for c in m.caveats)
    assert len(m.results["top_units_by_share_count"]) <= 25


def test_thresholds_are_the_verified_ones(ms):
    assert [t["chf"] for t in P.THRESHOLDS] == [150_000, 230_000, 300_000, 2_000_000, 8_700_000]
    m = ms["procurement_threshold_bunching"]
    assert [r["threshold_chf"] for r in m.results["thresholds"]] == [t["chf"] for t in P.THRESHOLDS]
    assert m.base_rate["placebos"]
    assert "Anhang 4" in " ".join(m.caveats)


def test_bunching_detects_planted_excess():
    rng = random.Random(1)
    vals = [int(50_000 * (1 - rng.random()) ** -0.8) for _ in range(30000)]
    t = 200_000
    vals = [v for v in vals if not (t <= v < 1.05 * t)] + [rng.randint(int(0.96 * t), t - 1) for _ in range(600)]
    s = P._window_stats(P._window_values([{"value_chf": v} for v in vals], t), t)
    assert s["rel_excess_below"] > 0.3 and s["contrast"] > 0.3


def test_supplier_concentration(ms):
    m = ms["procurement_supplier_concentration"]
    rp = m.results["repeat_direct_award_pairs"]
    assert rp["observed_pairs"] > 0 and rp["null_global_popularity"]["mean"] > 0
    assert m.claims_tested[0].verdict in {"not supported", "inconclusive"}
    assert "seed" in m.method
    for k in ("top_units_by_hhi_value", "top_units_by_top_direct_supplier_share"):
        assert len(m.results[k]) <= 25


def test_withheld_suppliers_are_excluded_not_merged():
    """Contracts with supplier null (WP28 privacy withholding) neither crash nor become one 'supplier'."""
    base = P.load()
    named = [c for c in base if c["supplier"]]
    withheld = [{**c, "supplier": None, "supplier_withheld": True} for c in named[:200]]
    with_null = [dict(c) for c in named[200:]] + withheld
    m = P.supplier_concentration(with_null)
    m.validate()
    cov = m.coverage
    assert cov["suppliers_withheld_contracts"] == 200
    assert cov["contracts"] == len(with_null)
    assert cov["contracts_with_named_supplier"] == len(with_null) - 200
    assert cov["suppliers_withheld_share_of_contracts"] == round(200 / len(with_null), 4)
    assert any("withheld" in c for c in m.caveats)
    # the same figures as on the named rows alone: withheld rows change nothing but the counts
    ref = P.supplier_concentration([dict(c) for c in named[200:]])
    assert m.results["repeat_direct_award_pairs"] == ref.results["repeat_direct_award_pairs"]
    assert m.results["top_units_by_hhi_value"] == ref.results["top_units_by_hhi_value"]
    assert cov["distinct_suppliers_after_key_merge"] == ref.coverage["distinct_suppliers_after_key_merge"]
    # direct awards and bunching do not look at suppliers
    da = P.direct_awards(with_null)
    da.validate()
    P.threshold_bunching(with_null).validate()
    # the withheld share by value is computed from the rows; the direct-awards measure carries the same coverage
    chf = sum(c["value_chf"] for c in withheld)
    assert cov["suppliers_withheld_chf"] == chf
    assert cov["suppliers_withheld_share_of_chf"] == round(chf / sum(c["value_chf"] for c in with_null), 4)
    assert da.coverage["suppliers_withheld_contracts"] == 200
    assert any("supplier name is not published" in c for c in da.caveats)


def test_person_heuristic():
    assert P.looks_like_person("Hans Muster")
    assert P.looks_like_person("Anne-Marie Dupont")
    assert not P.looks_like_person("Muster AG")
    assert not P.looks_like_person("Swisscom (Schweiz) AG")
    assert P.public_label("Hans Muster") == P.NP_LABEL


def test_no_natural_person_labels_in_output(ms):
    for m in ms.values():
        for s in _walk_strings(m.results):
            assert not P.looks_like_person(s) or s == P.NP_LABEL, s


def test_determinism():
    a = [json.loads(json.dumps(vars(m), default=str)) for m in P.run()]
    b = [json.loads(json.dumps(vars(m), default=str)) for m in P.run()]
    for x, y in zip(a, b):
        x.pop("generated_at"), y.pop("generated_at")
        assert x == y
