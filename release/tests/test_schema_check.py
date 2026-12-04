"""Table-schema check of the shipped harvest files (st_release.schema_check) and its release gate."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from st_release import publish as pub
from st_release import schema_check as sc

from release_fixture import make_repo

SCHEMA = {"fields": [
    {"name": "id", "type": "string", "constraints": {"required": True, "unique": True}},
    {"name": "n", "type": "integer", "constraints": {"minimum": 0}},
    {"name": "x", "type": "number"},
    {"name": "ok", "type": "boolean"},
    {"name": "day", "type": "date"},
    {"name": "code", "type": "string", "constraints": {"pattern": r"[A-Z]{2}", "enum": ["BE", "ZH", "zh"]}},
    {"name": "tags", "type": "array"},
], "primaryKey": ["id"]}
GOOD = {"id": "a", "n": 0, "x": 1.5, "ok": False, "day": "2024-02-29", "code": "BE", "tags": []}


def problems(*rows):
    return sc.check_records("t", list(rows), SCHEMA)


def test_valid_rows_and_nulls_in_optional_fields_pass():
    assert problems(GOOD, {"id": "b", "n": None, "x": 2, "day": None}) == []


@pytest.mark.parametrize("change, expected", [
    ({"extra": 1}, "extra: field not in the schema"),
    ({"id": None}, "id: required value missing or null"),
    ({"n": True}, "n: not of type integer"),
    ({"n": 1.0}, "n: not of type integer"),
    ({"n": -1}, "n: below minimum 0"),
    ({"x": "1.5"}, "x: not of type number"),
    ({"x": float("nan")}, "x: not of type number"),
    ({"ok": 1}, "ok: not of type boolean"),
    ({"day": "2025-02-29"}, "day: not of type date"),
    ({"day": "203-06-20"}, "day: not of type date"),
    ({"day": "2024-1-05"}, "day: not of type date"),
    ({"day": "2024-01-05T00:00"}, "day: not of type date"),
    ({"code": "zh"}, "code: does not match"),
    ({"code": "GE"}, "code: value not in enum"),
    ({"tags": "a"}, "tags: not of type array"),
])
def test_each_violation_is_reported(change, expected):
    out = problems({**GOOD, **change})
    assert len(out) == 1 and out[0].startswith(f"t: {expected}"), out


def test_missing_required_field():
    row = dict(GOOD)
    del row["id"]
    assert problems(row) == ["t: id: required value missing or null (1 rows, e.g. rows [0])"]


def test_duplicates_in_unique_field_and_primary_key():
    out = problems(GOOD, {**GOOD}, {**GOOD, "id": "b"})
    assert out == ["t: id: 1 duplicate values in a unique field", "t: primaryKey ['id']: 1 duplicates"]


def test_problems_are_grouped_with_counts_and_examples():
    rows = [{**GOOD, "id": str(i), "n": -1} for i in range(5)]
    assert problems(*rows) == ["t: n: below minimum 0 (5 rows, e.g. rows [0, 1, 2])"]


def test_records_must_be_a_list_of_objects():
    assert sc.check_records("t", {"a": 1}, SCHEMA) == ["t: records are not a list of objects"]
    assert sc.check_records("t", [1], SCHEMA) == ["t: records are not a list of objects"]


def _res(tmp_path: Path, doc, **kw) -> dict:
    (tmp_path / "f.json").write_text(doc if isinstance(doc, str) else json.dumps(doc))
    return {"name": "f", "path": "f.json", "schema": SCHEMA, **kw}


def test_resource_with_records_key_and_top_level(tmp_path):
    res = _res(tmp_path, {"generated_at": "x", "rows": [GOOD]}, records="rows", required_top_level=["generated_at"])
    assert sc.check_resource(res, tmp_path) == []
    res = _res(tmp_path, {"rows": [GOOD]}, records="rows", required_top_level=["generated_at"])
    assert sc.check_resource(res, tmp_path) == ["f: top-level key 'generated_at' missing"]
    res = _res(tmp_path, {"other": []}, records="rows")
    assert sc.check_resource(res, tmp_path) == ["f: records key 'rows' missing"]
    res = _res(tmp_path, [GOOD], records="rows")
    assert sc.check_resource(res, tmp_path)[0].startswith("f: expected an object")


def test_unreadable_file_fails(tmp_path):
    assert sc.check_resource(_res(tmp_path, '[{"id": '), tmp_path)[0].startswith("f: cannot be read or parsed")
    res = {"name": "g", "path": "gone.json", "schema": SCHEMA}
    assert sc.check_resource(res, tmp_path)[0].startswith("g: cannot be read or parsed")


def test_unknown_type_in_a_schema_is_an_error():
    with pytest.raises(ValueError):
        sc.check_records("t", [{"a": 1}], {"fields": [{"name": "a", "type": "decimal"}]})


def test_cli_exit_codes(tmp_path, capsys):
    (tmp_path / "f.json").write_text(json.dumps([GOOD]))
    s = tmp_path / "schemas.json"
    s.write_text(json.dumps({"resources": [{"name": "f", "path": "f.json", "schema": SCHEMA}]}))
    assert sc.main(["--root", str(tmp_path), "--schemas", str(s)]) == 0
    (tmp_path / "f.json").write_text(json.dumps([{**GOOD, "n": -2}]))
    assert sc.main(["--root", str(tmp_path), "--schemas", str(s)]) == 1
    assert "1 problem(s)" in capsys.readouterr().out


# ------------------------------------------------------------------------------------ the real files
def test_real_harvest_files_match_their_schemas():
    assert sc.check(pub.REPO) == []


def test_every_shipped_harvest_file_has_a_schema():
    entries = pub.load_allowlist()
    pub.schema_gate(entries, pub.REPO)  # raises if a shipped file has no schema or fails it
    covered = {r["path"] for r in sc.load()}
    shipped = {e["source"] for e in entries if e.get("source", "").startswith("harvest/public/data/")}
    assert shipped - covered == pub.SCHEMA_EXEMPT


def test_schemas_are_shipped_with_the_data():
    assert any(e.get("source") == "release/st_release/schemas.json" for e in pub.load_allowlist())


# --------------------------------------------------------------------------------------- the gate
def test_gate_stops_on_a_shipped_file_without_schema(tmp_path):
    repo = make_repo(tmp_path)
    entries = repo["entries"] + [{"source": "harvest/public/data/politicians.json",
                                  "dest": "data/harvest/politicians.json", "origin": "repo", "reason": "x"}]
    with pytest.raises(pub.PreconditionError, match="without a table schema.*politicians.json"):
        pub.schema_gate(entries, repo["root"])


def test_gate_stops_on_a_new_field(tmp_path):
    repo = make_repo(tmp_path)
    fin = repo["data"] / "finance_disclosures.json"
    doc = json.loads(fin.read_text())
    doc["donations"][0]["home_address"] = "x"
    fin.write_text(json.dumps(doc))
    with pytest.raises(pub.PreconditionError, match="home_address: field not in the schema"):
        pub.schema_gate(repo["entries"], repo["root"])


def test_gate_stops_without_a_schema_file(tmp_path):
    repo = make_repo(tmp_path)
    (repo["root"] / "release/st_release/schemas.json").unlink()
    with pytest.raises(pub.PreconditionError, match="no table schemas"):
        pub.schema_gate(repo["entries"], repo["root"])


def test_any_type_accepts_every_value():
    schema = {"fields": [{"name": "a", "type": "any"}]}
    assert sc.check_records("t", [{"a": v} for v in (1, "x", None, [], {}, True)], schema) == []


def test_a_number_is_not_a_date():
    assert problems({**GOOD, "day": 20240101})[0].startswith("t: day: not of type date")


def test_maximum_is_inclusive():
    schema = {"fields": [{"name": "n", "type": "integer", "constraints": {"maximum": 10}}]}
    assert sc.check_records("t", [{"n": 10}], schema) == []
    assert sc.check_records("t", [{"n": 11}], schema)[0].startswith("t: n: above maximum 10")
