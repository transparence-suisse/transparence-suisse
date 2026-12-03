import pytest

from st_rules import contact_details as cd

from conftest import write_json


@pytest.mark.parametrize("s", [
    "WWF Schweiz service@wwf.ch",
    "Puidoux, +41 21 625 90 30",
    "Bern 031 123 45 67",
    "tel 0041 31 123 45 67",
])
def test_flags(s):
    assert list(cd.find_hits(s))


@pytest.mark.parametrize("s", [
    "Schweizerischer Gewerbeverband",
    "CHE-123.456.789",
    "2021-2024 report, 1234567890 rows",
    "https://example.org/a",
])
def test_clean(s):
    assert not list(cd.find_hits(s))


def test_check_aggregates_per_file(tmp_path):
    d = tmp_path / "harvest" / "public" / "data"
    d.mkdir(parents=True)
    write_json(d / "a.json", {"names": [{"name": "X info@example.org"}, {"name": "Y"}]})
    write_json(d / "b.json", {"names": [{"name": "Y"}]})
    v = cd.check(tmp_path)
    assert [x.file for x in v] == ["harvest/public/data/a.json"]
