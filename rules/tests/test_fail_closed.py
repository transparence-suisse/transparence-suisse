"""A publication rule that cannot read a file has not checked it, so the file fails the rule.

Before this, a damaged JSON file, an unreadable page or a broken gzip counted as clean: the checks would
pass on exactly the files they had not looked at.
"""

from __future__ import annotations

import gzip
from pathlib import Path

from st_rules import contact_details, person_metrics, person_ranking, private_persons

DAMAGED = '[{"name": "x", "email": '


def _data(tmp_path: Path) -> Path:
    d = tmp_path / "harvest" / "public" / "data"
    d.mkdir(parents=True)
    return d


def _only_unreadable(vs, rule, file):
    assert len(vs) == 1, vs
    v = vs[0]
    assert (v.rule, v.file, v.line) == (rule, file, 1)
    assert v.message.startswith("cannot be read or parsed, so it was not checked")


def test_private_persons_json(tmp_path):
    p = _data(tmp_path) / "a.json"
    p.write_text(DAMAGED)
    _only_unreadable(private_persons.check_json(p, tmp_path), "private-persons", "harvest/public/data/a.json")


def test_private_persons_html_not_utf8(tmp_path):
    p = tmp_path / "page.html"
    p.write_bytes(b"<p>\xff\xfe</p>")
    _only_unreadable(private_persons.check_html(p, tmp_path), "private-persons", "page.html")


def test_private_persons_html_missing(tmp_path):
    _only_unreadable(private_persons.check_html(tmp_path / "gone.html", tmp_path), "private-persons", "gone.html")


def test_person_ranking(tmp_path):
    p = _data(tmp_path) / "a.json"
    p.write_text(DAMAGED)
    _only_unreadable(person_ranking.check_file(p, tmp_path), "no-person-ranking", "harvest/public/data/a.json")


def test_person_metrics_json_and_gzip(tmp_path):
    d = _data(tmp_path)
    (d / "a.json").write_text(DAMAGED)
    (d / "b.json.gz").write_bytes(b"not gzip")
    (d / "c.json.gz").write_bytes(gzip.compress(DAMAGED.encode()))
    (d / "ok.json").write_text("[]")
    vs = person_metrics.check(tmp_path)
    assert sorted(v.file for v in vs) == [
        "harvest/public/data/a.json", "harvest/public/data/b.json.gz", "harvest/public/data/c.json.gz"]
    assert all(v.rule == "no-person-metrics" and "not checked" in v.message for v in vs)


def test_contact_details_json_gzip_and_ledger(tmp_path):
    d = _data(tmp_path)
    (d / "a.json").write_text(DAMAGED)
    (d / "b.json.gz").write_bytes(b"not gzip")
    (d / "ok.json").write_text('{"x": 1}')
    ledger = tmp_path / "ledger.json"
    ledger.write_text(DAMAGED)
    vs = contact_details.check(tmp_path, ledger)
    assert sorted(v.file for v in vs) == sorted(
        ["harvest/public/data/a.json", "harvest/public/data/b.json.gz", str(ledger)])
    assert all(v.rule == "contact-details" and "not checked" in v.message for v in vs)


def test_valid_files_still_pass(tmp_path):
    d = _data(tmp_path)
    (d / "ok.json").write_text('[{"label": "Verband X"}]')
    assert person_metrics.check(tmp_path) == []
    assert contact_details.check(tmp_path) == []
    assert person_ranking.check_file(d / "ok.json", tmp_path) == []
    assert private_persons.check_json(d / "ok.json", tmp_path) == []
