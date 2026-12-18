import json
from datetime import UTC, date, datetime

import pytest
from st_adapters.base import doc_for_file, retrieved_on
from st_release import retrieved as rt


def test_every_adapter_input_has_a_download_date():
    table = json.loads(rt.TABLE.read_text(encoding="utf-8"))
    assert rt.missing(table, rt.adapter_inputs()) == []
    for name, entry in table["files"].items():
        date.fromisoformat(entry["date"])
        assert entry["evidence"].strip(), name


def test_update_dates_only_changed_inputs():
    table = {"files": {"a.json": {"date": "2026-01-01", "evidence": "x"}, "b.json": {"date": "2026-01-01", "evidence": "x"}}}
    done = rt.update(table, {"a.json", "leads.json"}, {"a.json", "b.json"}, date(2026, 12, 10))
    assert done == ["a.json"]
    assert table["files"]["a.json"]["date"] == "2026-12-10"
    assert table["files"]["b.json"]["date"] == "2026-01-01"
    assert "leads.json" not in table["files"]


def test_parliament_dump_files_take_the_dump_date_even_when_patched_later():
    table = {"files": {"politicians.json": {"date": "2026-09-10", "evidence": "x"}}}
    # politicians.json was rewritten (ids added) but the dump itself is from September: no new date
    assert rt.update(table, {"politicians.json"}, {"politicians.json"}, date(2026, 12, 18), meta="2026-09-10") == []
    assert table["files"]["politicians.json"]["date"] == "2026-09-10"
    # a new dump moves the date, whether or not git sees the file as changed
    assert rt.update(table, set(), {"politicians.json"}, date(2026, 12, 18), meta="2026-12-18") == ["politicians.json"]
    assert table["files"]["politicians.json"] == {"date": "2026-12-18", "evidence": "parliament dump, generated_at in _meta.json"}


def test_observations_carry_the_download_date_not_the_build_time(tmp_path):
    f = tmp_path / "x.json"
    f.write_text("[]")
    assert retrieved_on(f) is None  # fixture directory without a table
    (tmp_path / "_retrieved.json").write_text(json.dumps({"files": {"x.json": {"date": "2026-09-10", "evidence": "e"}}}))
    assert retrieved_on(f) == datetime(2026, 9, 10, tzinfo=UTC)
    assert doc_for_file("s", f).retrieved_at == datetime(2026, 9, 10, tzinfo=UTC)
    g = tmp_path / "y.json"
    g.write_text("[]")
    with pytest.raises(KeyError):
        retrieved_on(g)
