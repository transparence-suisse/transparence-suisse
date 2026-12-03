import json
import re

import pytest

from st_measures import soe_boards as S

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


@pytest.fixture(scope="module")
def m():
    (x,) = S.run()
    return x


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def test_registry_rows_all_sourced():
    reg = S.load_registry()
    assert len(reg) >= 40
    for r in reg:
        assert r["source_url"].startswith("https://"), r["name"]
        assert r["checked_on"] and r["ownership_basis"] and r["owner"]
        assert r["category"] in S.CATEGORIES
        if r["uid"]:
            assert re.fullmatch(r"CHE-\d{3}\.\d{3}\.\d{3}", r["uid"])
    assert sum(1 for r in reg if r["category"] == "cantonal_bank") == 24
    assert len({r["name"] for r in reg}) == len(reg)


def test_envelope_validates(m):
    m.validate()
    assert m.name == "soe_boards"
    assert any("Unvereinbarkeitsregeln" in c.claim and "ParlG Art. 14" in c.source for c in m.claims_tested)
    assert all(c.verdict in {"supported", "not supported", "inconclusive"} for c in m.claims_tested)


def test_no_person_identifiers(m):
    blob = json.dumps(m.results, ensure_ascii=False) + json.dumps(m.coverage, ensure_ascii=False)
    texts = list(_strings(m.results)) + list(_strings(m.coverage)) + list(_strings(m.base_rate))
    assert not any(UUID.search(t) for t in texts)
    for k in ("politician_id", "person_number", "first_name", "last_name", "full_name", "PersonNumber"):
        assert k not in blob
    pols = json.loads((S.DATA / "politicians.json").read_text(encoding="utf-8"))
    names = {p["last_name"] for p in pols if len(p["last_name"]) > 4}
    assert not any(n in blob for n in names)
    for row in m.results["by_party"]:
        v = row["soe_mandates"]
        assert isinstance(v, str) or v >= S.MIN_CELL


def test_matching_sums_reconcile(m):
    mt = m.coverage["matching"]
    assert mt["matched_mandates"] == mt["matched_mandates_by_uid"] + mt["matched_mandates_by_name"]
    assert mt["fuzzy_matches"] == 0
    r = m.results
    assert r["soe_mandates"] == mt["matched_mandates"]
    for key in ("by_category", "by_owner_level", "by_role_type"):
        assert sum(r[key].values()) == r["soe_mandates"]
    b = m.base_rate
    assert b["all_mandates"] == m.coverage["mandates"]
    assert b["share_of_all_mandates_pct"] == round(100 * r["soe_mandates"] / b["all_mandates"], 2)


REG = [
    {"name": "Basler Kantonalbank", "alt_names": ["BKB"], "uid": "CHE-108.954.493", "owner": "BS",
     "category": "cantonal_bank"},
    {"name": "Post AG", "alt_names": [], "uid": None, "owner": "Bund", "category": "federal_enterprise"},
]
ORGS = [
    {"id": "o1", "name": "Anderer Name; Autre nom", "uid": "CHE-108.954.493", "legal_form": "AG"},
    {"id": "o2", "name": "Post-AG; Poste SA", "uid": None, "legal_form": "AG"},
    {"id": "o3", "name": "Basler Kantonalbanken Verein", "uid": None, "legal_form": "Verein"},
    {"id": "o4", "name": "Post AG Schweiz", "uid": "CHE-000.000.000", "legal_form": "AG"},
]


def _mand(oid, name="x"):
    return {"id": f"m-{oid}", "organization_id": oid, "organization_name": name, "role_title": "mitglied",
            "politician_id": "p"}


def test_uid_first_then_exact_normalised_name_only():
    got = S.match_mandates([_mand("o1"), _mand("o2"), _mand("o3"), _mand("o4"), _mand(None, "BKB"),
                            _mand(None, "Basler  Kantonalbank.")], ORGS, REG)
    by = {(m["organization_id"], m["organization_name"]): (r["name"], h) for m, r, h in got}
    assert by[("o1", "x")] == ("Basler Kantonalbank", "uid")  # UID wins although the name differs
    assert by[("o2", "x")] == ("Post AG", "name")  # punctuation/case normalised, exact otherwise
    assert ("o3", "x") not in by  # a longer name that merely contains a registry name: no match
    assert ("o4", "x") not in by  # prefix of a name is not a match
    assert by[(None, "BKB")] == ("Basler Kantonalbank", "name")  # listed alternative name, orphan mandate
    assert by[(None, "Basler  Kantonalbank.")][1] == "name"
    assert len(got) == 4


def test_no_fuzzy_helpers():
    import inspect
    src = inspect.getsource(S)
    assert "difflib" not in src and "levenshtein" not in src.lower() and "rapidfuzz" not in src


def test_role_types_and_levels():
    assert S.role_type("praesident") == "presidency" and S.role_type("Präsident(in)") == "presidency"
    assert S.role_type("geschaeftsfuehrend") == "management"
    assert S.role_type("Mitglied") == "member" and S.role_type(None) == "other"
    assert S.owner_level({"owner_level": "municipal"}) == "municipal"
    reg = S.load_registry()
    assert {r["owner_level"] for r in reg} <= set(S.LEVELS)
    assert all((r["owner_level"] == "federal") == (r["owner"] == "Bund") for r in reg)
    assert any(r["owner_level"] == "municipal" for r in reg)


def test_candidates_reconcile(m):
    cands = json.loads(S.CANDIDATES.read_text(encoding="utf-8"))
    reg_names = {r["name"] for r in S.load_registry()}
    cc = m.coverage["candidates"]
    assert cc["candidates"] == len(cands) == sum(cc[k] for k in S.CAND_STATUSES)
    for c in cands:
        assert c["status"] in S.CAND_STATUSES and c["reason"]
        if c["status"] == "confirmed_soe":
            assert c["registry_name"] in reg_names and c["source_url"].startswith("https://")
        if c["status"] == "confirmed_not_soe":
            assert c["source_url"]
    # every candidate with legal form Oeffentlich-rechtlich/Staatlich is in the list
    orgs = json.loads((S.DATA / "organizations.json").read_text(encoding="utf-8"))
    ids = {c["organization_id"] for c in cands}
    mand = {x["organization_id"] for x in json.loads((S.DATA / "mandates.json").read_text(encoding="utf-8"))}
    for o in orgs:
        if o["legal_form"] in ("Oeffentlich-rechtlich", "Staatlich") and o["id"] in mand:
            assert o["id"] in ids


def test_no_organisation_names_in_output(m):
    blob = json.dumps([m.results, m.coverage, m.base_rate], ensure_ascii=False)
    for c in json.loads(S.CANDIDATES.read_text(encoding="utf-8")):
        if c["status"] == "confirmed_soe":
            assert c["name"].split(";")[0] not in blob
