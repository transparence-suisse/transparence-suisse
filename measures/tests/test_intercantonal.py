import json
import re

import pytest

from st_measures import intercantonal as I


@pytest.fixture(scope="module")
def doc():
    return I.load()


@pytest.fixture(scope="module")
def ms():
    pub, cons = I.run()
    return pub, cons


def test_both_validate_and_name_claims(ms):
    for m in ms:
        m.validate()
        assert m.claims_tested[0].claim
        assert m.base_rate["refutes"]


def test_every_field_has_source_date_and_reason_when_null(doc):
    for c in doc["conferences"]:
        for key in ("legal_form", "seat", "secretariat"):
            assert c[key]["checked_on"]
        for name, f in c["publishes"].items():
            assert f["checked_on"], (c["id"], name)
            if f["value"] is None:
                assert f["reason"], (c["id"], name)
            else:
                assert f["url"].startswith("http"), (c["id"], name)


def test_no_person_named_in_inventory(doc):
    # secretariats are organisations; no field may carry a personal title or a name-like role holder
    blob = json.dumps(doc, ensure_ascii=False)
    assert not re.search(r"\b(Generalsekretär(in)?|Präsident(in)?|Herr|Frau|Dr\.)\s+[A-ZÄÖÜ][a-zäöüé]+\s+[A-ZÄÖÜ][a-zäöüé]+", blob)
    for c in doc["conferences"]:
        assert "keine Namen" in c["secretariat"]["value"]


def test_publication_counts_add_up(ms, doc):
    r = ms[0].results
    n = len(doc["conferences"])
    assert r["n_conferences"] == n
    for t in r["per_field"].values():
        assert t["yes"] + t["not_found"] + t["no_by_policy"] + t["unverified"] == n
    assert r["per_field"]["interest_register"]["yes"] == 0


def test_federal_reference_is_a_rule_not_a_number(ms):
    b = ms[0].base_rate
    assert b["kind"].startswith("rule")
    assert any("BGÖ" in x["ref"] for x in b["federal_rules"])


def test_concordat_count_comes_from_the_listed_collection(doc, ms):
    c = doc["concordats"]
    agr = [x for x in c["listed"] if x["kind"] == "agreement"]
    assert c["count"] == len(agr) > 100  # the count is the list, not a typed number
    assert c["count_subordinate_texts"] + c["count"] == c["count_all_texts"] == len(c["listed"])
    assert c["list_complete"] is False and c["list_complete_reason"] and c["count_basis"]
    assert len({x["lexfind_id"] for x in c["listed"]}) == len(c["listed"])
    assert all(x["url"].startswith("https://www.lexfind.ch/tol/") for x in c["listed"])
    # the six agreements found by hand before the collection was read must all be in it
    assert {"1.2-1", "1.2-2", "8.1-1", "8.7-1", "9.4-1", "9.5-3"} <= {x["isr"] for x in c["listed"]}
    # a responsible conference is only set where a source says so
    for x in c["listed"]:
        if x["responsible_conference"]:
            assert x["responsible_stated_in"] and x["responsible_source_url"].startswith("http")
    r = ms[0].results["concordats"]
    assert r["agreements_in_collection"] == c["count"]
    assert sum(r["chapters"].values()) == c["count"]
    assert ms[0].coverage["concordats_listed"] == len(c["listed"])


def test_matching_is_exact_name_only_and_uid_zero(ms, doc):
    r = ms[1].results
    assert r["match_methods"]["uid"] == 0
    alias = I._aliases(doc)
    assert all(a == I.norm(a) for a in alias)
    # a truncated name or an abbreviation must never count as a match
    assert I.norm("Konferenz der") not in alias
    total_exact = sum(v["consultations_exact_name"] for v in r["per_conference"].values())
    assert total_exact <= r["match_methods"]["exact_normalised_name"]
    for v in r["per_conference"].values():
        assert v["share_exact_name"] <= v["upper_bound_share_not_published"]


def test_exact_counts_recomputed_independently(ms, doc):
    resp = json.loads(I.RESPONDENTS.read_text(encoding="utf-8"))
    alias = I._aliases(doc)
    seen: dict[str, set[int]] = {}
    for i, p in enumerate(resp["per_consultation"]):
        for n in p["names"]:
            k = I.norm(n["name"])
            if k in alias:
                seen.setdefault(alias[k], set()).add(i)
    for k, v in ms[1].results["per_conference"].items():
        assert v["consultations_exact_name"] == len(seen.get(k, set()))


def test_base_rate_cantons(ms):
    b = ms[1].results["base_rate"]
    assert b["cantons_identified"] == 26
    assert 0 < b["cantons_mean_share"] <= 1
    assert ms[1].results["invited_list_available"] is False
