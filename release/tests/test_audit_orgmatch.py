import json

import pytest

from st_release.audit_orgmatch import (
    CORRECT, FALSE_MERGE, UNVERIFIABLE, LindasOracle, allocate, build_query, classify,
    format_uid, label_key, parse_bindings, stratified_sample, summarise,
)
from st_release.stats import clopper_pearson


# --- Clopper-Pearson vs published values (Clopper & Pearson 1934 tables / R binom.test) ---------
@pytest.mark.parametrize(
    "k,n,lo,hi",
    [
        (0, 10, 0.0, 0.3085),
        (5, 10, 0.1871, 0.8129),
        (10, 10, 0.6915, 1.0),
        (1, 20, 0.0013, 0.2487),
        (3, 3, 0.2924, 1.0),
        (7, 20, 0.1539, 0.5922),
        (0, 400, 0.0, 0.0092),  # glasshouse ACCURACY.md: 0/400 -> 0.92 %
    ],
)
def test_clopper_pearson_known_values(k, n, lo, hi):
    got_lo, got_hi = clopper_pearson(k, n)
    assert got_lo == pytest.approx(lo, abs=6e-4)
    assert got_hi == pytest.approx(hi, abs=6e-4)


def test_clopper_pearson_rule_of_98():
    # even a clean sample of 100 cannot prove 98 %: lower bound 0.9638
    assert clopper_pearson(100, 100)[0] < 0.98
    assert clopper_pearson(200, 200)[0] > 0.98 - 0.002  # ~0.9817
    with pytest.raises(ValueError):
        clopper_pearson(5, 4)


# --- classification --------------------------------------------------------------------------
def test_label_key_and_uid():
    assert label_key("  Economie  Suisse ") == "economie suisse"
    assert format_uid("CHE105833663") == "CHE-105.833.663"


def test_classify_correct():
    m = {"a ag": ["CHE-1"], "a": ["CHE-1"]}
    assert classify(["A AG", "A"], m).verdict == CORRECT


def test_classify_false_merge():
    m = {"diana fea bv": ["CHE-1"], "diana romande": ["CHE-2"]}
    c = classify(["DIANA FEA BV", "Diana Romande"], m)
    assert c.verdict == FALSE_MERGE and c.reason == "distinct_uids"


def test_classify_unverifiable_cases():
    assert classify(["X", "x "], {"x": ["CHE-1"]}).reason == "single_distinct_label"  # case-only variants
    assert classify(["X", "Y"], {"x": ["CHE-1"]}).verdict == UNVERIFIABLE  # one resolves
    assert classify(["X", "Y"], {}).verdict == UNVERIFIABLE
    # ambiguous legal name (2 UIDs) does not count as resolvable
    assert classify(["X", "Y"], {"x": ["CHE-1", "CHE-9"], "y": ["CHE-1"]}).verdict == UNVERIFIABLE


# --- sampling --------------------------------------------------------------------------------
def _pool():
    return [{"id": f"{s}{i:03d}", "stratum": s} for s, k in (("a", 60), ("b", 30), ("c", 10)) for i in range(k)]


def test_allocate_proportional_and_exact():
    assert allocate({"a": 60, "b": 30, "c": 10}, 20) == {"a": 12, "b": 6, "c": 2}
    assert sum(allocate({"a": 7, "b": 5, "c": 3}, 4).values()) == 4
    assert allocate({"a": 2}, 10) == {"a": 2}


def test_sampling_is_deterministic_and_seed_sensitive():
    s1 = stratified_sample(_pool(), 20, 7)
    s2 = stratified_sample(list(reversed(_pool())), 20, 7)  # input order must not matter
    assert [c["id"] for c in s1] == [c["id"] for c in s2]
    assert len(s1) == 20
    assert [c["id"] for c in s1] != [c["id"] for c in stratified_sample(_pool(), 20, 8)]
    assert sum(c["stratum"] == "a" for c in s1) == 12


# --- oracle: cache, batching, throttle, no network ---------------------------------------------
def _payload(rows):
    return {"results": {"bindings": [
        {"name": {"value": n}, "id": {"value": f"https://register.ld.admin.ch/zefix/company/1/UID/{u}"}}
        for n, u in rows]}}


def test_parse_bindings():
    got = parse_bindings(_payload([("Economiesuisse", "CHE105833663"), ("economiesuisse", "CHE105833663")]))
    assert got == {"economiesuisse": {"CHE-105.833.663"}}


def test_query_escapes():
    q = build_query(['a"b\\c'], 10)
    assert '"a\\"b\\\\c"' in q and "LIMIT 10" in q


def test_oracle_caches_batches_and_throttles(tmp_path):
    calls, sleeps = [], []
    t = [0.0]

    def fetch(q):
        calls.append(q)
        return _payload([("Alpha AG", "CHE100000001")])

    def sleep(d):
        sleeps.append(d)
        t[0] += d

    o = LindasOracle(tmp_path, fetch=fetch, batch=2, max_rps=2.0, sleep=sleep, clock=lambda: t[0])
    res = o.lookup(["alpha ag", "beta", "gamma"])
    assert res == {"alpha ag": ["CHE-100.000.001"], "beta": [], "gamma": []}
    assert len(calls) == 2 and o.requests == 2
    assert sleeps and all(abs(s - 0.5) < 1e-9 for s in sleeps)  # 2 requests/s
    # second run is fully served from cache, no network
    o2 = LindasOracle(tmp_path, fetch=lambda q: pytest.fail("network used"), batch=2)
    assert o2.lookup(["alpha ag", "beta"]) == {"alpha ag": ["CHE-100.000.001"], "beta": []}
    assert len(list((tmp_path / "raw").glob("*.json"))) == 2


def test_oracle_refuses_truncated_result(tmp_path):
    o = LindasOracle(tmp_path, fetch=lambda q: _payload([("a", "CHE100000001")] * 3), limit=3, sleep=lambda d: None)
    with pytest.raises(RuntimeError, match="LIMIT"):
        o.lookup(["a"])


def test_summarise_precision_and_pairs():
    rows = (
        [{"stratum": "x+y", "sources": ["x", "y"], "verdict": CORRECT, "reason": "single_uid"}] * 9
        + [{"stratum": "x+y", "sources": ["x", "y"], "verdict": FALSE_MERGE, "reason": "distinct_uids"}]
        + [{"stratum": "x+z", "sources": ["x", "z"], "verdict": UNVERIFIABLE, "reason": "0_resolvable_label"}] * 5
    )
    s = summarise(rows)
    assert s["precision"]["k"] == 9 and s["precision"]["n"] == 10
    assert s["unverifiable_share"] == pytest.approx(5 / 15)
    assert s["clears_threshold"] is False
    assert s["by_source_pair"]["x+y"]["precision"]["n"] == 10
    assert s["by_source_pair"]["x+z"]["precision"]["point"] is None
    json.dumps(s)
