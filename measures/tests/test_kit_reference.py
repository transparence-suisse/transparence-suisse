"""Kit reference values: computed from published record files, aggregate only."""
import json
from collections import Counter

import pytest

from st_measures import kit_reference as K


@pytest.fixture(scope="module")
def ms():
    return {m.name: m for m in K.run()}


def test_both_validate_and_name_their_claim(ms):
    assert set(ms) == {"kit_consultancy_contracts", "kit_declarations_per_member"}
    for m in ms.values():
        m.validate()
        assert m.base_rate["refutes"]
        assert m.claims_tested[0].verdict in ("supported", "not supported", "inconclusive")


def test_inputs_are_record_files_that_ship():
    layers = json.loads((K.REPO_ROOT / "rules/st_rules/layers.json").read_text())["layers"]
    for f in ("procurement.json", "person_interest.json", "cantonal_interests.json"):
        assert layers[f] == "record"


def test_consultancy_matches_a_direct_count(ms):
    r = ms["kit_consultancy_contracts"].results
    contracts = json.loads((K.DATA / "procurement.json").read_text())["contracts"]
    words = ("beratung", "unterstützung", "unterstutzung", "studie", "gutachten", "expertise", "kommunikation",
             "öffentlichkeitsarbeit", "offentlichkeitsarbeit")
    direct = [c for c in contracts if any(w in (c.get("object") or "").lower() for w in words)]
    assert r["consultancy_contracts"] == len(direct)
    assert r["consultancy_chf"] == sum(c["value_chf"] for c in direct)
    assert r["contracts"] == len(contracts)
    assert 0 < r["units_with_consultancy"] <= r["units"]
    assert r["of_those_with_consultancy"] <= r["units_with_at_least_20_contracts"] <= r["units"]


def test_consultancy_pattern():
    for label in ("Beratung Informatik", "UNTERSTÜTZUNG", "Machbarkeitsstudie", "Öffentlichkeitsarbeit"):
        assert K.CONSULTANCY.search(label)
    for label in ("Bauarbeiten", "Lieferung Fahrzeuge", ""):
        assert not K.CONSULTANCY.search(label)


def test_per_member_summary():
    s = K.per_member(Counter({"a": 1, "b": 2, "c": 5, "d": 8}))
    assert s == {"declarations": 16, "members": 4, "declarations_per_member": 4.0, "median_per_member": 3.5,
                 "share_of_members_with_at_least_2": 0.75, "share_of_members_with_at_least_5": 0.5}


def test_declarations_match_the_registers(ms):
    r = ms["kit_declarations_per_member"].results
    fed = json.loads((K.DATA / "person_interest.json").read_text())
    assert r["federal"]["declarations"] == len(fed)
    assert r["federal"]["members"] == len({x["person_number"] for x in fed})
    cant = json.loads((K.DATA / "cantonal_interests.json").read_text())["declarations"]
    assert set(r["per_canton"]) == {x["canton"] for x in cant}
    assert sum(v["declarations"] for v in r["per_canton"].values()) == len(cant)


def test_no_member_named_or_listed(ms):
    m = ms["kit_declarations_per_member"]
    text = json.dumps(m.results, ensure_ascii=False)
    fed = json.loads((K.DATA / "person_interest.json").read_text())
    assert not any(x["name"] in text for x in fed[:200])
    assert "person_number" not in text
    for v in [m.results["federal"], *m.results["per_canton"].values()]:
        assert set(v) <= {"parliament", "declarations", "members", "declarations_per_member", "median_per_member",
                          "share_of_members_with_at_least_2", "share_of_members_with_at_least_5"}
