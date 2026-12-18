import json
import re
from dataclasses import asdict

import pytest

from st_measures import register_gaps as G

SLUGS = {"intervention_drafting", "gifts_hospitality", "member_shareholdings", "mandate_income_bands",
         "register_versioning", "legislative_footprint", "group_secretariat_funding", "cooling_off",
         "procurement_below_threshold_ocds", "intercantonal_level"}
FORBIDDEN_KEYS = {"PersonNumber", "FirstName", "LastName", "SubmittedBy", "person_number", "member",
                  "members", "voter", "voters"}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("ST_OFFLINE", "1")  # tests never hit the network; they use the cache if present


@pytest.fixture(scope="module")
def ms():
    import os
    os.environ["ST_OFFLINE"] = "1"
    try:
        return G.run(write_readme=False)
    finally:
        os.environ.pop("ST_OFFLINE", None)


def _walk(path, obj):
    """Independent resolver: step through the JSON by hand."""
    for tok in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        obj = obj[int(tok[1:-1])] if tok.startswith("[") else obj[tok]
    return obj


def _keys(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _keys(v)
    elif isinstance(x, list):
        for v in x:
            yield from _keys(v)


def test_one_measurement_per_gap_and_envelope_validates(ms):
    assert {m.name for m in ms} == {f"gap_{s}" for s in SLUGS}
    for m in ms:
        m.validate()
        assert m.reproducibility.endswith("--only register_gaps")


def test_every_evidence_value_equals_its_cited_file_key(ms):
    from st_measures import consultation_periods as CP
    from st_measures import intercantonal as IC
    from st_measures import lead_extracts as LE
    from st_measures import procurement as PR
    env = {x.name: {"results": x.results, "base_rate": x.base_rate} for x in [*IC.run(), *CP.run(), *PR.run()]}
    snap = LE.load()
    defs = G.load_definitions()
    assert len(ms) == len(defs["gaps"])
    for m, gap in zip(ms, defs["gaps"]):
        assert m.results["evidence"], m.name
        for e, d in zip(m.results["evidence"], gap["evidence"]):
            if d["file"] in snap["files"]:  # local-only lead file: the value comes from the committed snapshot
                assert e["source"] == G.LEAD_SNAPSHOT_SOURCE
                raw = LE.lookup(snap, d["file"], d["path"], d.get("agg"))
                if d.get("per"):  # a share of another evidence value of the same gap
                    raw = raw / next(x["value"] for x in m.results["evidence"] if x["id"] == d["per"])
                assert e["value"] == raw, (m.name, e["id"])
                assert e["path"] == f'files["{d["file"]}"].values["{LE.key(d["path"], d.get("agg"))}"]'
                continue
            if d["file"].startswith("build/measures/"):
                data = env[d["file"].removeprefix("build/measures/").removesuffix(".json")]
                assert e["source"] == d["file"]
            else:
                data = json.loads((G.PUBLIC / d["file"]).read_text(encoding="utf-8"))
                assert e["source"] == f"harvest/public/data/{d['file']}"
            if d.get("agg") or d.get("per"):  # derived: a count of list items, or a share of another evidence value
                assert isinstance(e["value"], (int, float)), (m.name, e["id"])
            else:
                assert e["value"] == _walk(d["path"], data), (m.name, e["id"])
            assert e["path"] == d["path"]


def test_base_rates_come_from_evidence(ms):
    for m in ms:
        ids = {e["id"]: e for e in m.results["evidence"]}
        for r in m.base_rate["rates"]:
            assert r["value"] == ids[r["id"]]["value"]
        assert m.base_rate["reading"]


def test_group_secretariat_gap_welds_the_refuted_claim(ms):
    m = next(x for x in ms if x.name == "gap_group_secretariat_funding")
    rates = {r["id"]: r["value"] for r in m.base_rate["rates"]}
    # follows the groups register (0.842 before the 2026-12-01 correction, 0.820 in September, 0.813 in December 2026);
    # the value itself comes from lead_extracts.json, so what is tested is that the share stays a share of most groups
    assert 0.6 < rates["grp_ext"] < 1
    assert m.base_rate["claims_refuted"]
    assert any(c.source.startswith("retraction ledger") for c in m.claims_tested)


ALLOWED = re.compile(r"Art\.\s?\d+\w*|Abs\.\s?\d+\w*|\b\d{2}\.\d{3,4}\b|\b(?:19|20)\d{2}\b|CHF\s?\d[\d\s’]*\d|Bst\.|"
                     r"\b\d{1,2}\.\s(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\b")


def test_no_hand_typed_numbers_in_prose():
    defs = G.load_definitions()
    for gap in defs["gaps"]:
        prose = [gap["what_is_not_recorded"], gap["base_rate_reading"], gap["claim"]["why"],
                 gap["reform"]["proposal"], gap["reform"]["closes"], *gap["caveats"],
                 *(c["what"] for c in gap["reform"]["comparative"]),
                 *(e["label"] for e in gap["evidence"]), *(x["why"] for x in gap.get("extra_claims", []))]
        for p in prose:
            left = re.sub(r"\{\{\w+\}\}", "", ALLOWED.sub("", p))
            assert not re.search(r"\d", left), (gap["slug"], p)


def test_tokens_resolve_and_prose_is_free_of_placeholders(ms):
    for m in ms:
        text = json.dumps(asdict(m), ensure_ascii=False)
        assert "{{" not in text


def test_legal_references_carry_verification_state(ms):
    unverified = 0
    for m in ms:
        for x in m.results["legal_basis"]:
            assert isinstance(x["verified"], bool) and x["note"]
            if x["verified"]:
                assert x["consolidation"] and (x["eli"] or "iSR" in x["ref"])  # intercantonal texts have no ELI
            else:
                unverified += 1
    assert unverified >= 1  # the absence of a cooling-off rule: no statute text to read (OR 663c is repealed; Art. 734d is verified)


def test_comparative_practice_is_labelled_as_context(ms):
    for m in ms:
        assert m.results["reform"]["status_of_comparisons"].startswith("context")
        for c in m.results["reform"]["comparative"]:
            assert "Kontext" in c["what"] or "laut" in c["what"]


def test_every_gap_tests_the_generic_claim(ms):
    for m in ms:
        c = m.claims_tested[0]
        assert c.claim.startswith("Die Schweizer Register genügen")
        assert c.verdict in {"supported", "not supported", "inconclusive"}


def test_no_per_member_data_in_outputs(ms):
    for m in ms:
        assert not (set(_keys(asdict(m)["results"])) & FORBIDDEN_KEYS)
        for b in m.results["reform_history"]["businesses"]:
            for v in b.get("roll_call_votes", []):
                assert set(v["by_group"]) and all(set(c) == {"yes", "no", "abstain", "not_voting"}
                                                  for c in v["by_group"].values())


def test_aggregation_is_by_group_only():
    rows = [{"ParlGroupName": "A", "DecisionText": "Ja", "PersonNumber": 1, "LastName": "X"},
            {"ParlGroupName": "A", "DecisionText": "Nein"},
            {"ParlGroupName": None, "DecisionText": "Enthaltung"},
            {"ParlGroupName": "B", "DecisionText": "Hat nicht teilgenommen"}]
    out = G.aggregate_votings(rows)
    assert out == {G.NO_GROUP: {"yes": 0, "no": 0, "abstain": 1, "not_voting": 0},
                   "A": {"yes": 1, "no": 1, "abstain": 0, "not_voting": 0},
                   "B": {"yes": 0, "no": 0, "abstain": 0, "not_voting": 1}}
    assert "X" not in json.dumps(out)


def test_voting_queries_never_select_member_identity(monkeypatch):
    seen = []

    def fake(entity, params):
        seen.append((entity, params))
        if entity == "Vote":
            return [{"ID": 7, "Subject": "Gesamtabstimmung", "MeaningYes": "Antrag der Minderheit Muster",
                     "MeaningNo": None, "VoteEnd": "/Date(1575311049105)/", "SessionName": "S"}], None
        return [{"ParlGroupName": "A", "DecisionText": "Ja"}], 1

    monkeypatch.setattr(G, "odata_query", fake)
    votes = G.fetch_votes(1)
    sel = next(p["$select"] for e, p in seen if e == "Voting")
    assert not ({"PersonNumber", "FirstName", "LastName"} & set(sel.split(",")))
    assert "Muster" not in json.dumps(votes)
    assert votes[0]["by_group"] == {"A": {"yes": 1, "no": 0, "abstain": 0, "not_voting": 0}}


def test_anon_text():
    assert G.anon_text("Antrag der Minderheit Jauslin (Eintreten)") == "Antrag der Minderheit (Eintreten)"
    assert G.anon_text("Antrag der Mehrheit (Festhalten)") == "Antrag der Mehrheit (Festhalten)"


def test_deterministic_output_given_cache():
    a = [asdict(m) for m in G.build_measurements()]
    b = [asdict(m) for m in G.build_measurements()]
    for x in a + b:
        x.pop("generated_at")
    assert a == b
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_readme_generated_from_data_and_deterministic(ms):
    r1, r2 = G.render_readme(ms), G.render_readme(ms)
    assert r1 == r2
    for m in ms:
        assert f'id="{m.name}"' in r1
        for e in m.results["evidence"]:
            if e["role"] in ("effect", "base_rate"):
                assert e["display"] in r1
    assert "NICHT VERIFIZIERT" in r1


def test_committed_readme_lists_every_gap():
    text = G.README.read_text(encoding="utf-8")
    for s in SLUGS:
        assert f'id="gap_{s}"' in text


def test_intercantonal_gap_reads_measurements_and_names_no_person(ms):
    m = next(x for x in ms if x.name == "gap_intercantonal_level")
    assert {e["source"] for e in m.results["evidence"]} == {
        "build/measures/intercantonal_publication.json", "build/measures/intercantonal_consultations.json"}
    assert m.base_rate["reading"] and "Schluss" in m.base_rate["reading"]
    assert not set(_keys(asdict(m))) & FORBIDDEN_KEYS
    assert m.results["reform_history"]["curated"] == 0  # no Curia Vista search for this gap yet


# ----------------------------------------------------------------------- WP29: offline, outcomes, Fedlex

def test_run_is_offline_and_deterministic(monkeypatch):
    """The measures CLI must not touch the network: the history is a committed snapshot."""
    import urllib.request

    def boom(*a, **k):
        raise AssertionError("network access during st_measures run")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    monkeypatch.delenv("ST_OFFLINE", raising=False)
    a = G.build_measurements()
    b = G.build_measurements()
    assert all(m.results["reform_history"]["retrieved"] == m.results["reform_history"]["curated"] for m in a)
    assert [m.results["reform_history"] for m in a] == [m.results["reform_history"] for m in b]


def test_gap_outcomes_agree_with_reform_attempts(ms):
    """Same status-trail rule as reform_attempts.derive_outcome: a rejected motion is never shown as 'Stellungnahme'."""
    from st_measures import reform_attempts as RA

    att = RA.load_data()["snapshot"]["attempts"]
    seen = 0
    for m in ms:
        for b in m.results["reform_history"]["businesses"]:
            if b["short_number"] in att and b["type_abbreviation"] in RA.ADOPT_STATUS:
                assert b["outcome"] == att[b["short_number"]]["outcome"], b["short_number"]
                seen += 1
    assert seen > 10
    by = {b["short_number"]: b for m in ms for b in m.results["reform_history"]["businesses"]}
    for n in ("24.4235", "17.3095"):
        assert by[n]["outcome"] == "nicht angenommen"
    assert not any("Stellungnahme" in k for m in ms for k in m.results["reform_history"]["by_outcome"])


def test_history_snapshot_covers_every_curated_business():
    snap = G.load_history()["businesses"]
    for gap in G.load_definitions()["gaps"]:
        for h in gap["history_businesses"]:
            assert h["n"] in snap and snap[h["n"]]["available"], h["n"]


def test_legal_references_use_the_version_in_force_not_a_future_one(ms):
    import datetime

    from st_measures import fedlex as FX

    snap = FX.load()
    today = datetime.date.today().isoformat()
    assert snap["retrieved"] <= today
    for act in snap["acts"].values():
        assert act["consolidation"] <= snap["retrieved"], act
        assert act["in_force_until"] is None or act["in_force_until"] >= snap["retrieved"]
    for m in ms:
        for x in m.results["legal_basis"]:
            if x["source"] == "fedlex":
                assert x["consolidation"] <= x["retrieved"] <= today
                assert x["ref_fr"] and "Art." not in x["ref_fr"]


def test_vlg_and_vpib_are_resolved_and_the_kdk_agreement_names_lexfind(ms):
    refs = {x["ref"]: x for m in ms for x in m.results["legal_basis"]}
    assert refs["VlG Art. 7"]["verified"] and refs["VlG Art. 7"]["eli"] == "cc/2005/542"
    assert refs["VPiB Art. 9a"]["verified"] and refs["VPiB Art. 9a"]["eli"] == "cc/2012/613"
    kdk = next(x for k, x in refs.items() if "Konferenz der Kantonsregierungen" in k)
    assert kdk["source"] == "lexfind" and "Fedlex" not in kdk["note"].split(";")[0]
    for m in ms:
        text = json.dumps(m.results["legal_basis"], ensure_ascii=False)
        assert "in diesem Lauf" not in text and "nicht aufgelöst" not in text


def test_each_gap_lists_only_sources_it_uses(ms):
    for m in ms:
        assert m.sources and len(m.sources) < 8
    drafting = next(m for m in ms if m.name == "gap_intervention_drafting")
    assert "bkb_procurement" not in drafting.sources


def test_gap_texts_are_german_not_english(ms):
    for m in ms:
        for c in m.caveats:
            assert not re.search(r"\b(the|is|are|of)\b", c), c


def test_group_secretariat_count_and_share_share_one_base(ms):
    """Companies (hosts) and groups are different units: the share is groups over all examined groups, both
    numbers derived from the same list in the file."""
    m = next(x for x in ms if x.name == "gap_group_secretariat_funding")
    ev = {e["id"]: e for e in m.results["evidence"]}
    src = G.PUBLIC / "group_findings.json"
    if not src.exists():
        pytest.skip("group_findings.json is a local-only lead file (clean checkout)")
    data = json.loads(src.read_text(encoding="utf-8"))
    hosts = data["findings"]["secretariats_provided_by_a_company"]["groups"]
    assert ev["grp_company"]["value"] == len(hosts)
    assert ev["grp_company_groups"]["value"] == sum(len(h["groups"]) for h in hosts)
    assert ev["grp_company_share"]["value"] == ev["grp_company_groups"]["value"] / ev["grp_subject"]["value"]


def test_relationship_counts_name_their_definition(ms):
    m = next(x for x in ms if x.name == "gap_register_versioning")
    ev = {e["id"]: e for e in m.results["evidence"]}
    assert "mindestens einer" in ev["bh_rel"]["label"] and "mindestens drei" in ev["bh_rel3"]["label"]
    assert ev["bh_rel"]["value"] >= ev["bh_rel3"]["value"]


def test_procurement_gap_and_measures_state_the_same_withheld_numbers(ms):
    """WP33-1: the gap page reads the withheld-supplier coverage from procurement.json, like the measures page."""
    cov = json.loads((G.PUBLIC / "procurement.json").read_text(encoding="utf-8"))["coverage"]
    gap = next(m for m in ms if m.name == "gap_procurement_below_threshold_ocds")
    ev = {e["id"]: e for e in gap.results["evidence"]}
    assert ev["pr_withheld"]["value"] == cov["suppliers_withheld_contracts"]
    assert ev["pr_withheld"]["source"].endswith("/procurement.json")
    assert ev["pr_withheld_chf"]["value"] == cov["suppliers_withheld_chf"]
    from st_measures import procurement as P
    produced = {m.name: m for m in P.run()}
    mcov = produced["procurement_direct_awards"].coverage
    assert mcov["suppliers_withheld_contracts"] == cov["suppliers_withheld_contracts"]
    assert mcov["suppliers_withheld_chf"] == cov["suppliers_withheld_chf"]
    caveat = next(c for c in gap.caveats if "Lieferantenname ist nicht veröffentlicht" in c or "nicht veröffentlicht" in c)
    assert ev["pr_withheld"]["display"] in caveat and ev["pr_withheld_chf"]["display"] in caveat
