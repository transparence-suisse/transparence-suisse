import gzip
import json

from st_rules import contact_details as cd

from conftest import write_json


def test_gz_files_scanned_for_contacts_and_street_in_authority(tmp_path):
    d = tmp_path / "harvest" / "public" / "data"
    d.mkdir(parents=True)
    (d / "ok.json.gz").write_bytes(gzip.compress(json.dumps(
        {"awards": [{"authority": "Gemeinde Beispiel, Bauamt"}, {"authority": "Plateforme 10"}]}).encode()))
    (d / "bad.json.gz").write_bytes(gzip.compress(json.dumps(
        {"awards": [{"authority": "Gemeinde Beispiel, Dorfstrasse 74, 8000 Beispiel"},
                    {"authority": "Amt X, Telefon 055 251 32 10"},
                    {"authority": "Amt Y", "note": "erika@example.org"}]}).encode()))
    v = cd.check(tmp_path)
    assert {x.file for x in v} == {"harvest/public/data/bad.json.gz"}
    assert len(v) == 3     # street, phone, e-mail


def test_ledger_snapshot_scanned(tmp_path):
    led = write_json(tmp_path / "ledger.json", {"observations": [{"label": "Amt Z erika@example.org"}]})
    assert len(cd.check(tmp_path, led)) == 1
    clean = write_json(tmp_path / "l2.json", {"observations": [{"label": "Amt Z"}]})
    assert cd.check(tmp_path, clean) == []
