from st_release.refresh_guard import compare


def pkg(*res):
    return {"resources": [dict(r) for r in res]}


def test_small_drop_and_growth_pass_as_notes():
    problems, notes = compare(pkg({"path": "a.json", "rowCount": 100}, {"path": "b.json", "rowCount": 10}),
                              pkg({"path": "a.json", "rowCount": 97}, {"path": "b.json", "rowCount": 12}), {}, {})
    assert problems == [] and len(notes) == 2


def test_large_row_drop_stops():
    problems, _ = compare(pkg({"path": "a.json", "rowCount": 100}), pkg({"path": "a.json", "rowCount": 90}), {}, {})
    assert problems and "a.json" in problems[0]


def test_vanished_resource_stops_and_new_one_is_noted():
    problems, notes = compare(pkg({"path": "a.json", "rowCount": 5}), pkg({"path": "c.json", "rowCount": 5}), {}, {})
    assert problems == ["a.json: resource is gone"] and notes == ["c.json: new resource"]


def test_documents_are_checked_by_size():
    old = pkg({"path": "d.json", "rowCount": 1})
    assert compare(old, old, {"d.json": 1000}, {"d.json": 700})[0]
    assert not compare(old, old, {"d.json": 1000}, {"d.json": 900})[0]
    assert compare(old, old, {"d.json": 1000}, {"d.json": None})[0] == ["d.json: file is missing"]


def test_thresholds_are_parameters():
    a, b = pkg({"path": "a.json", "rowCount": 100}), pkg({"path": "a.json", "rowCount": 90})
    assert not compare(a, b, {}, {}, max_row_drop=0.2)[0]
