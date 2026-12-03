"""Adjudication tool: deterministic blind sampling, server save/resume, report math (offline)."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

from st_release import adjudicate as adj
from st_release.stats import clopper_pearson


def _links():
    rows = []
    for i in range(60):
        rows.append({"id": f"f{i:03}", "link_tier": "fuzzy", "source_ids": ["a", "b"],
                     "roles": ["r"], "anchor": None, "labels": [f"Foo {i} Verband", f"Foo {i}"]})
    for i in range(40):
        rows.append({"id": f"e{i:03}", "link_tier": "exact", "source_ids": ["a", "b"],
                     "roles": [], "anchor": None, "labels": [f"Bar {i} AG", f"Bar {i} SA"]})
    rows.append({"id": "p000", "link_tier": "fuzzy", "source_ids": ["a", "b"], "roles": [],
                 "anchor": None, "labels": ["Max Muster"]})
    rows.append({"id": "a000", "link_tier": "anchored", "source_ids": ["a", "b"], "roles": [],
                 "anchor": "uid=1", "labels": ["Zed AG"]})
    return rows


def _sample(**kw):
    return adj.build_sample(_links(), seed=7, n_fuzzy=12, n_exact=8, forms=lambda lab: [],
                            is_person=lambda r: r["id"].startswith("p"), **kw)


def test_sample_deterministic_and_composition():
    a, b = _sample(), _sample()
    assert a == b
    tiers = [c["tier"] for c in a["clusters"]]
    assert tiers.count("fuzzy") == 12 and tiers.count("exact") == 8
    assert a["dropped_person_like"] == {"fuzzy": 1, "exact": 0}
    assert all(c["id"] != "p000" and c["tier"] != "anchored" for c in a["clusters"])
    assert adj.build_sample(_links(), seed=8, n_fuzzy=12, n_exact=8, forms=lambda x: [],
                            is_person=lambda r: False)["clusters"] != a["clusters"]


def test_person_heuristic():
    assert adj.looks_like_person("Dr. F.G. Pfister")
    assert adj.looks_like_person("Herr Hans Muster")
    assert not adj.looks_like_person("Muster Holding AG")
    assert not adj.looks_like_person("Schweizerischer Gewerbeverband")


def test_order_blind_and_independent_of_tier():
    s = _sample()
    order = adj.review_order(s)
    assert sorted(order) == sorted(c["id"] for c in s["clusters"])
    assert order == adj.review_order(s)
    s2 = json.loads(json.dumps(s))
    for c in s2["clusters"]:
        c["tier"] = "exact"
    assert adj.review_order(s2) == order
    # not simply grouped by tier
    tier_of = {c["id"]: c["tier"] for c in s["clusters"]}
    assert len({tier_of[i] for i in order[:6]}) == 2
    for c in s["clusters"]:
        assert "tier" not in adj.blind_item(c)


@pytest.fixture
def served(tmp_path):
    sp, lp = tmp_path / "sample.json", tmp_path / "labels.json"
    sp.write_text(json.dumps(_sample()))
    store = adj.Store(sp, lp)
    srv = adj.make_server(store, 0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield store, f"http://127.0.0.1:{srv.server_address[1]}", lp, sp
    srv.shutdown()
    srv.server_close()


def _get(url):
    with urllib.request.urlopen(url) as r:
        return r.read()


def _post(url, obj):
    req = urllib.request.Request(url, json.dumps(obj).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def test_server_save_resume_and_blind(served):
    store, base, lp, sp = served
    assert b"gleiche Organisation" in _get(base + "/")
    st = json.loads(_get(base + "/api/state"))
    assert st == {"total": 20, "done": 0, "next": 0}
    it = json.loads(_get(base + "/api/item?i=0"))
    assert "tier" not in json.dumps(it) and it["labels"][0]["search"]["zefix"].startswith("https://www.zefix.ch")
    st = _post(base + "/api/answer", {"id": it["id"], "verdict": "same", "note": "Sitz gleich"})
    assert st["done"] == 1 and st["next"] == 1
    assert json.loads(lp.read_text())["labels"][it["id"]] == {"verdict": "same", "note": "Sitz gleich"}
    # resume: a fresh store on the same files starts after the answered case, answer is shown back
    again = adj.Store(sp, lp)
    assert again.state()["next"] == 1
    assert again.item(0)["answer"]["verdict"] == "same"
    # overwrite
    _post(base + "/api/answer", {"id": it["id"], "verdict": "unclear", "note": ""})
    assert json.loads(lp.read_text())["labels"][it["id"]]["verdict"] == "unclear"
    assert not list(lp.parent.glob("*.tmp"))


def test_server_rejects_bad_input(served):
    _, base, lp, _ = served
    for body in ({"id": "nope", "verdict": "same"}, {"id": "e000", "verdict": "maybe"}, {}):
        with pytest.raises(urllib.error.HTTPError) as e:
            _post(base + "/api/answer", body)
        assert e.value.code == 400
    assert not lp.exists()
    req = urllib.request.Request(base + "/api/state", headers={"Origin": "http://evil.example"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError) as e:
        _get(base + "/api/item?i=999")
    assert e.value.code == 404


def test_report_math(tmp_path):
    s = _sample()
    ids = {t: [c["id"] for c in s["clusters"] if c["tier"] == t] for t in ("fuzzy", "exact")}
    labels = {i: {"verdict": "same", "note": ""} for i in ids["exact"]}
    for k, i in enumerate(ids["fuzzy"]):
        labels[i] = {"verdict": ["same", "different", "unclear"][k % 3] if k < 6 else "same", "note": ""}
    sp, lp, out = tmp_path / "s.json", tmp_path / "l.json", tmp_path / "sum.json"
    sp.write_text(json.dumps(s))
    lp.write_text(json.dumps({"labels": labels}))
    r = adj.report(sp, lp, out)
    f = r["tiers"]["fuzzy"]
    assert (f["labelled"], f["same"], f["different"], f["unclear"]) == (12, 8, 2, 2)
    assert f["precision"] == pytest.approx(0.8)
    assert f["ci95_lower"] == pytest.approx(clopper_pearson(8, 10)[0])
    e = r["tiers"]["exact"]
    assert e["precision"] == 1.0 and e["ci95_lower"] == pytest.approx(clopper_pearson(8, 8)[0])
    assert r["decision"] == {"threshold": 0.95, "fuzzy_meets_threshold": False, "exact_review_triggered": False}
    assert json.loads(out.read_text())["tiers"]["fuzzy"]["same"] == 8
    assert "stay unpublished" in adj.format_report(r)


def test_report_threshold_and_exact_failure():
    stats = {
        "fuzzy": {"ci95_lower": clopper_pearson(118, 120)[0], "different": 2},
        "exact": {"ci95_lower": 0.9, "different": 1},
    }
    d = adj.decide(stats)
    assert d["fuzzy_meets_threshold"] is False and d["exact_review_triggered"] is True
    stats["fuzzy"]["ci95_lower"] = clopper_pearson(120, 120)[0]
    assert adj.decide(stats)["fuzzy_meets_threshold"] is True
    assert adj.decide({"fuzzy": {"ci95_lower": None, "different": 0},
                       "exact": {"ci95_lower": None, "different": 0}})["fuzzy_meets_threshold"] is False
