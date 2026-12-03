import json
import re
from dataclasses import asdict

import pytest

from st_measures import reform_attempts as RA
from st_measures import register_gaps as G

FORBIDDEN_KEYS = {"SubmittedBy", "PersonNumber", "FirstName", "LastName", "person_number", "author", "authors",
                  "member", "members", "voter", "voters"}
DECISIONS = {"direct", "related", "rejected"}


@pytest.fixture(scope="module")
def data():
    return RA.load_data()


@pytest.fixture(scope="module")
def ms():
    return RA.run()


def _keys(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _keys(v)
    elif isinstance(x, list):
        for v in x:
            yield from _keys(v)


def test_every_register_gap_is_searched(data):
    slugs = {g["slug"] for g in G.load_definitions()["gaps"]}
    assert set(data["config"]["gaps"]) == slugs  # WP22: no gap may be left unsearched
    for g in data["config"]["gaps"].values():
        assert g["search"] and all(s["field"] in ("Title", "SubmittedText") and s["terms"] for s in g["search"])
        assert g["hits"]


def test_every_hit_has_a_decision_and_a_reason(data):
    for slug, g in data["config"]["gaps"].items():
        seen = set()
        for h in g["hits"]:
            assert h["decision"] in DECISIONS, (slug, h["n"])
            assert h["why"].strip(), (slug, h["n"])
            assert h["terms"], (slug, h["n"])
            assert h["n"] not in seen
            seen.add(h["n"])


def test_selected_businesses_are_in_the_snapshot_and_in_scope(data):
    since, until = data["config"]["period"]["since"], data["config"]["period"]["until"]
    snap = data["snapshot"]["attempts"]
    assert set(snap) == set(RA.selected_numbers(data["config"]))
    for n, a in snap.items():
        assert a["available"], n
        assert a["type"] in RA.TYPES.values(), n
        assert since <= a["submitted"] < until, n
        assert a["link"].startswith("https://www.parlament.ch/") and str(a["id"]) in a["link"]


def test_no_individual_member_is_named_anywhere(data):
    text = json.dumps(data, ensure_ascii=False)
    assert not (set(_keys(data)) & FORBIDDEN_KEYS)
    for a in data["snapshot"]["attempts"].values():
        b = a["submitting_body"]
        assert set(b) <= {"class", "name", "council"}
        if b["class"] in ("Einzelmitglied", "nicht angegeben"):
            assert "name" not in b
        else:
            assert b["class"] in ("Fraktion", "Kommission oder Büro") and b["name"]
        for v in a["roll_call_votes"]:
            assert all(set(c) == {"yes", "no", "abstain", "not_voting"} for c in v["by_group"].values())
    assert "Proceedings" not in text and "SubmittedBy" not in text  # proceedings quote members by name
    assert not re.search(r"\b(?:Minderheit|minorité)\s+[A-ZÄÖÜ][a-zäöü]+", text)


def test_submitting_body_never_returns_a_personal_name():
    assert RA.submitting_body("Muster Hans", "Nationalrat") == {"class": "Einzelmitglied", "council": "Nationalrat"}
    assert RA.submitting_body(None, "Ständerat") == {"class": "nicht angegeben", "council": "Ständerat"}
    assert RA.submitting_body("FDP-Liberale Fraktion", "Nationalrat")["class"] == "Fraktion"
    assert RA.submitting_body("Staatspolitische Kommission SPK-N", "Nationalrat")["class"] == "Kommission oder Büro"
    assert "Muster" not in json.dumps(RA.submitting_body("Muster Hans", "Nationalrat"))


def test_voting_queries_never_select_member_identity(monkeypatch):
    seen = []

    def fake(entity, params):
        seen.append((entity, params))
        if entity == "Business":
            return [{"ID": 7, "BusinessShortNumber": "1.1", "BusinessTypeAbbreviation": "Mo.",
                     "BusinessTypeName": "Motion", "Title": "T", "SubmissionDate": "/Date(1500000000000)/",
                     "SubmissionCouncilName": "Nationalrat", "SubmittedBy": "Muster Hans",
                     "BusinessStatusText": "Erledigt", "BusinessStatusDate": "/Date(1500000000000)/"}], None
        if entity == "BusinessStatus":
            return [{"BusinessStatusId": 24, "BusinessStatusName": "Im Rat noch nicht behandelt",
                     "BusinessStatusDate": "/Date(1500000000000)/"}], None
        if entity == "Vote":
            return [{"ID": 9, "Subject": "Gesamtabstimmung", "MeaningYes": "Antrag der Minderheit Muster",
                     "MeaningNo": None, "VoteEnd": "/Date(1575311049105)/", "SessionName": "S"}], None
        return [{"ParlGroupName": "A", "DecisionText": "Ja"}], 1

    monkeypatch.setattr(RA, "odata_query", fake)
    a = RA.fetch_attempt("1.1")
    sel = next(p["$select"] for e, p in seen if e == "Voting")
    assert not ({"PersonNumber", "FirstName", "LastName"} & set(sel.split(",")))
    assert "Muster" not in json.dumps(a)
    assert a["outcome"] == "nicht angenommen" and a["submitting_body"]["class"] == "Einzelmitglied"
    assert a["roll_call_votes"][0]["by_group"] == {"A": {"yes": 1, "no": 0, "abstain": 0, "not_voting": 0}}


def test_derive_outcome():
    d = RA.derive_outcome
    assert d("Pa. Iv.", "Erledigt", {1, 24}) == "Folge gegeben"
    assert d("Pa. Iv.", "Erledigt", {24}) == "keine Folge gegeben"
    assert d("Mo.", "Erledigt", {24, 26}) == "angenommen"
    assert d("Po.", "Erledigt", {24, 209}) == "angenommen"
    assert d("Mo.", "Erledigt", {24, 11}) == "Erstrat angenommen, Zweitrat nicht"
    assert d("Mo.", "Erledigt", {24}) == "nicht angenommen"
    assert d("Pa. Iv.", "In Nationalrat geplant", {208}) == "hängig"


def test_search_builds_type_period_and_term_filters(monkeypatch):
    seen = []

    def fake(entity, params, **kw):
        seen.append(params)
        return [{"ID": 1, "BusinessShortNumber": "1.1", "BusinessTypeAbbreviation": "Mo.",
                 "Title": "Titel", "SubmissionDate": "/Date(1500000000000)/"}]

    monkeypatch.setattr(RA, "_need", fake)
    hits = RA.search_titles(["Karenz", ["Wechsel", "o'Brien"]], "2000-01-01", "2026-01-01", "SubmittedText")
    f = seen[1]["$filter"]
    assert "substringof('Wechsel',SubmittedText) and substringof('o''Brien',SubmittedText)" in f
    assert all(f"BusinessType eq {t}" in f for t in RA.TYPES)
    assert "datetime'2000-01-01T00:00:00'" in f and "datetime'2026-01-01T00:00:00'" in f
    assert hits[0]["terms"] == ["Karenz [SubmittedText]", "Wechsel + o'Brien [SubmittedText]"]


def test_base_rate_is_recomputed_independently(data):
    br = RA.base_rate(data)
    pop = data["snapshot"]["population"]
    seen = {}
    for g in data["config"]["gaps"].values():
        for h in g["hits"]:
            if h["decision"] == "direct":
                seen[h["n"]] = data["snapshot"]["attempts"][h["n"]]
    dec = [a for a in seen.values() if a["status"] == "Erledigt"]
    ad = [a for a in dec if a["outcome"] in ("angenommen", "Folge gegeben")]
    assert br["attempts"] == len(seen) and br["attempts_decided"] == len(dec) and br["attempts_adopted"] == len(ad)
    assert br["population_decided"] == sum(p["decided"] for p in pop.values())
    assert br["population_adopted"] == sum(p["adopted_decided"] for p in pop.values())
    expected = sum(
        sum(1 for a in dec if a["type"] == t) * pop[t]["adopted_decided"] / pop[t]["decided"] for t in pop)
    assert br["expected_adopted"] == pytest.approx(expected, abs=0.1)
    assert br["attempts_share_pct"] == round(100 * len(ad) / len(dec), 1)
    for p in pop.values():
        assert p["decided"] + p["pending"] == p["submitted"] and p["adopted_decided"] <= p["decided"]


def test_comparison_uses_the_same_types_and_period(data):
    assert set(data["snapshot"]["population"]) == set(RA.TYPES.values())
    assert data["config"]["period"]["since"] == "2000-01-01"


def test_measurement_names_the_claims_it_tests(ms):
    assert len(ms) == 1
    m = ms[0]
    m.validate()
    claims = {c.claim: c for c in m.claims_tested}
    assert len(claims) == 2
    for c in claims.values():
        assert c.verdict in {"supported", "not supported", "inconclusive"} and c.why and c.source
    assert m.base_rate["claim"] in claims
    assert m.reproducibility.endswith("--only reform_attempts")
    assert "curia_vista" in m.sources


def test_no_per_member_data_in_outputs(ms):
    assert not (set(_keys(asdict(ms[0])["results"])) & FORBIDDEN_KEYS)


def test_claim_verdicts_follow_the_numbers(data):
    br = RA.base_rate(data)
    gaps = {s: RA.gap_summary(data, s) for s in data["config"]["gaps"]}
    never, fail = RA.claim_verdicts(data, br, gaps)
    covered = [s for s, g in gaps.items() if g["direct"]]
    if len(covered) == len(gaps):
        assert never.verdict == "not supported"
    else:
        assert never.verdict != "not supported"
        from st_measures import register_gaps as G
        titles = {g["slug"]: g["title"] for g in G.load_definitions()["gaps"]}
        assert all(titles[s] in never.why for s in gaps if not gaps[s]["direct"])  # named by title, not by slug
    assert fail.verdict == ("not supported" if br["attempts_adopted"] else "supported")
    assert str(br["attempts_adopted"]) in fail.why and str(br["population_decided"]) in fail.why


def test_gaps_without_direct_attempt_say_so_in_the_readme(data):
    ra = G._attempts_data()
    for s, g in ra[1].items():
        md = "\n".join(G._attempts_gap_md(ra, s))
        assert ("Kein direkter früherer Vorstoss gefunden" in md) == (not g["direct"]), s


def test_readme_attempt_sections_come_only_from_the_data_file():
    """Every WP14 line the generator emits is in the committed README: no hand-written numbers."""
    ra = G._attempts_data()
    readme = G.README.read_text(encoding="utf-8")
    lines = G._attempts_overview_md(ra)
    for s in ra[1]:
        lines += G._attempts_gap_md(ra, s)
    for line in lines:
        assert line in readme, line[:100]
    assert "WP14" in readme


def test_every_direct_attempt_is_listed_with_link_and_outcome_in_the_readme(data):
    readme = G.README.read_text(encoding="utf-8")
    for slug in data["config"]["gaps"]:
        for a in RA.gap_attempts(data, slug):
            assert f"[{a['n']}]({a['link']})" in readme
            assert a["outcome"] in readme


def test_readme_numbers_in_attempt_sections_are_data_numbers(data):
    ra = G._attempts_data()
    br = ra[2]
    overview = "\n".join(G._attempts_overview_md(ra))
    for key in ("attempts", "attempts_decided", "attempts_adopted", "population_decided", "population_adopted"):
        assert str(br[key]) in overview
    for r in br["by_type"]:
        assert f"| {r['type']} | {r['attempts']} | {r['attempts_decided']} | {r['attempts_adopted']} | " in overview
    assert re.search(rf"{br['attempts_share_pct']} %", overview) and re.search(rf"{br['population_share_pct']} %", overview)
    assert f"{len([g for g in ra[1].values() if g['direct']])} von {len(ra[1])} Lücken" in overview
    assert data["snapshot"]["retrieved"] in overview
