import json
import random

from release_fixture import finance_obs, make_repo
from st_release import accuracy as acc
from st_release.stats import clopper_pearson


def pool(repo, n=60):
    """n observations, all citing donation 0..2 round-robin, with unique ids."""
    sha = repo["sha"]
    return [finance_obs(i % 3, sha, id=f"o-{i:04d}") for i in range(n)]


def test_sample_is_deterministic_and_independent_of_input_order(tmp_path):
    repo = make_repo(tmp_path)
    obs = pool(repo)
    a = [o["id"] for o in acc.draw_sample(obs, 10, seed=7)]
    shuffled = obs[:]
    random.Random(0).shuffle(shuffled)
    b = [o["id"] for o in acc.draw_sample(shuffled, 10, seed=7)]
    assert a == b and len(set(a)) == 10
    assert a != [o["id"] for o in acc.draw_sample(obs, 10, seed=8)]


def test_sample_never_exceeds_population(tmp_path):
    repo = make_repo(tmp_path)
    assert len(acc.draw_sample(pool(repo, 5), 300, seed=1)) == 5


def test_sample_ignores_observations_without_a_checker(tmp_path):
    repo = make_repo(tmp_path)
    odd = finance_obs(0, repo["sha"], id="odd")
    odd["document"]["uri"] = "harvest/public/data/unknown_file.json"
    assert "odd" not in {o["id"] for o in acc.draw_sample([odd, *pool(repo, 3)], 10, seed=1)}


def test_all_match_and_clopper_pearson_lower_bound(tmp_path):
    repo = make_repo(tmp_path)
    res = acc.run_audit(pool(repo, 50), repo["data"], n=50, seed=3)
    assert (res["match"], res["mismatch"], res["not_found"], res["unchecked"]) == (50, 0, 0, 0)
    assert res["cp_lower_95"] == clopper_pearson(50, 50)[0]
    assert 0.9 < res["cp_lower_95"] < 1.0
    assert res["by_file"] == {"finance_disclosures.json": {"match": 50}}


def test_changed_field_is_a_mismatch(tmp_path):
    repo = make_repo(tmp_path)
    bad = finance_obs(1, repo["sha"], id="bad")
    bad["attributes"]["amount_chf"] = "251"
    res = acc.run_audit([bad], repo["data"], n=5, seed=1)
    assert res["mismatch"] == 1 and res["match"] == 0
    assert "amount_chf" in res["problems"][0]["detail"][0]
    assert res["cp_lower_95"] == 0.0


def test_changed_label_and_pseudonym_flag_are_mismatches(tmp_path):
    repo = make_repo(tmp_path)
    wrong_label = finance_obs(1, repo["sha"], id="a")
    wrong_label["object"]["label"] = "Partei Z"
    wrong_kind = finance_obs(0, repo["sha"], id="b")
    wrong_kind["subject"]["type"] = "COMPANY"  # natural donor must be a pseudonymous donor node
    res = acc.run_audit([wrong_label, wrong_kind], repo["data"], n=5, seed=1)
    assert res["mismatch"] == 2


def test_missing_record_is_not_found(tmp_path):
    repo = make_repo(tmp_path)
    gone = finance_obs(1, repo["sha"], id="gone")
    gone["document"]["source_record_id"] = "contribution/99"
    res = acc.run_audit([gone], repo["data"], n=5, seed=1)
    assert res["not_found"] == 1 and res["match"] == 0


def test_changed_source_file_makes_observations_unchecked_not_matched(tmp_path):
    repo = make_repo(tmp_path)
    obs = pool(repo, 4)
    f = repo["data"] / "finance_disclosures.json"
    f.write_text(f.read_text() + " ")  # content hash no longer the one recorded at ingest
    res = acc.run_audit(obs, repo["data"], n=4, seed=1)
    assert res["unchecked"] == 4 and res["match"] == 0 and res["checked"] == 0
    assert res["strict_cp_lower_95"] == 0.0


def test_markdown_report_states_method_bound_and_limits(tmp_path):
    repo = make_repo(tmp_path)
    res = acc.run_audit(pool(repo, 30), repo["data"], n=30, seed=11)
    md = acc.render_markdown(res, "python -m st_release.accuracy --n 30 --seed 11")
    assert "seed 11" in md and "Clopper-Pearson" in md and "offline" in md.lower()
    assert "What this does not show" in md and "30 of 30" in md


def test_cli_writes_report(tmp_path):
    repo = make_repo(tmp_path)
    out = tmp_path / "ACCURACY.md"
    rc = acc.main(["--ledger", str(repo["ledger"]), "--data-dir", str(repo["data"]), "--n", "3",
                   "--seed", "5", "--out", str(out), "--json", str(tmp_path / "r.json")])
    assert rc == 0 and out.read_text().startswith("# Accuracy audit")
    assert json.loads((tmp_path / "r.json").read_text())["n_sampled"] == 3


def test_withheld_supplier_contract_label_matches(tmp_path):
    """A contract whose supplier is withheld is labelled 'supplier withheld / …' by the adapter;
    the checker must accept that prefix and still catch a wrong one."""
    row = {"year": 2023, "department": "EFD", "unit": "BIT", "supplier": None, "supplier_withheld": True,
           "zip": None, "place": None, "object": "Beratung", "procedure": "freihändig",
           "from": "2023-01-01", "to": "2023-12-31", "value_chf": 1000, "publication": None}
    (tmp_path / "procurement.json").write_text(json.dumps({"contracts": [row]}), encoding="utf-8")
    attrs = {"amount_chf": 1000, "year": 2023, "procedure": "freihändig", "awarding_department": "EFD",
             "awarding_unit": "BIT", "description": "Beratung", "publication": None, "supplier_zip": None}

    def obs(label):
        return {"predicate": "AWARDED_BY", "validity": {"valid_from": "2023-01-01", "valid_to": "2023-12-31"},
                "subject": {"type": "PROCUREMENT_CONTRACT", "label": label, "attributes": attrs},
                "object": {"type": "AGENCY", "label": "BIT (EFD)"}}

    good = acc.evaluate(acc.chk_procurement(obs("supplier withheld / Beratung / 2023 / x"), acc.Ctx(tmp_path)))
    bad = acc.evaluate(acc.chk_procurement(obs(" / Beratung / 2023 / x"), acc.Ctx(tmp_path)))
    assert good.status == "match" and bad.status == "mismatch"


def test_sample_does_not_depend_on_ids_or_retrieval_times(tmp_path):
    """Two builds of the same ledger assign new random ids and retrieval times; the sample must not change."""
    repo = make_repo(tmp_path)
    obs = [finance_obs(i % 3, repo["sha"], id=f"o-{i:04d}") for i in range(3)]
    for i, o in enumerate(obs):
        o["document"]["source_record_id"] = f"donation/{i}"
    extra = [json.loads(json.dumps(o)) for o in obs] * 1
    for j, o in enumerate(extra):
        o["document"]["source_record_id"] = f"donation/x{j}"
    build1 = obs + extra
    build2 = [json.loads(json.dumps(o)) for o in build1]
    for k, o in enumerate(build2):
        o["id"] = f"zz-{len(build2) - k:04d}"
        o["document"]["retrieved_at"] = "2030-01-01T00:00:00Z"
    key = lambda o: o["document"]["source_record_id"]  # noqa: E731
    assert [key(o) for o in acc.draw_sample(build1, 4, seed=3)] == [key(o) for o in acc.draw_sample(build2, 4, seed=3)]


def test_iso_date_keeps_only_calendar_dates():
    assert acc.iso_date("2024-02-29") == "2024-02-29"
    assert acc.iso_date("2024-02-29T10:00:00") == "2024-02-29"
    assert acc.iso_date("01.09.2026") == "2026-09-01"  # Swiss form, as in the access-badge register
    assert acc.iso_date(" 29.02.2024 ") == "2024-02-29"
    for v in ("190-01-01", "203-06-20", "2025-02-29", "31.02.2026", "1.9.2026", "", " ", None, 20240101):
        assert acc.iso_date(v) is None


def test_badge_register_date_in_swiss_form_matches_the_ledger(tmp_path):
    """The badge register writes its date as 01.09.2026; the ledger holds 2026-09-01. Both are the same date."""
    (tmp_path / "badges.json").write_text(json.dumps({
        "register_date": "01.09.2026", "chamber": "NR",
        "members": [{"member": "Muster Anna", "canton": "BE", "faction": "X", "badges": [
            {"type": "interest_representative", "employer": "Verband A"},
            {"type": "guest", "employer": ""}]}],
    }), encoding="utf-8")
    obs = {
        "subject": {"label": "Anna Muster", "attributes": {}},
        "object": {"label": "Verband A", "attributes": {}},
        "attributes": {"badge_count": 1, "register_date": "2026-09-01", "chamber": "NR"},
        "document": {"uri": "harvest/public/data/badges.json", "source_record_id": "badges/Muster Anna|Verband A"},
    }
    ctx = acc.Ctx(tmp_path)
    assert acc.evaluate(acc.chk_badges(obs, ctx)).status == acc.MATCH
    obs["attributes"]["register_date"] = "2026-01-09"  # day and month swapped
    assert acc.evaluate(acc.chk_badges(obs, ctx)).status == acc.MISMATCH


def test_register_name_accepts_the_official_name_of_the_matched_member():
    ok = lambda ledger, source: not acc.failures([acc.register_name("member", ledger, source)])  # noqa: E731
    assert ok("Nicolò Paganini", "Paganini Nicolo")
    assert ok("Judith Bellaiche", "Bellaïche Judith")
    assert ok("Christa Markwalder Bär", "Markwalder Christa")
    assert ok("Anna Muster-Beispiel", "Muster-Beispiel Anna")
    assert not ok("Christa Markwalder", "Markwalder Christa Bär")  # a register name part the ledger lacks
    assert not ok("Hans Muster", "Muster Anna")
    assert not ok("Hans Muster", "")


def test_cantonal_interest_containing_the_id_separator_is_found(tmp_path):
    (tmp_path / "cantonal_interests.json").write_text(json.dumps({"declarations": [{
        "canton": "BS", "parliament": "Grosser Rat", "member": "Anna Muster", "party": "X",
        "interest": "Verein A | Perspektiven", "role": "Präsident", "category": "Führung", "start": None, "end": None,
    }]}), encoding="utf-8")
    obs = {
        "subject": {"label": "Anna Muster", "attributes": {"canton": "BS", "parliament": "Grosser Rat", "party": "X"}},
        "object": {"label": "Verein A | Perspektiven", "attributes": {}},
        "attributes": {"role": "Präsident", "category": "Führung"},
        "document": {"uri": "harvest/public/data/cantonal_interests.json",
                     "source_record_id": "cantonal/BS/Anna Muster|Verein A | Perspektiven|Präsident|Führung|36"},
    }
    assert acc.evaluate(acc.chk_cantonal(obs, acc.Ctx(tmp_path))).status == acc.MATCH


def test_inverted_consultation_window_is_expected_empty():
    assert not acc.failures(acc.window(None, None, "1992-11-25", "1992-02-15"))
    assert acc.failures(acc.window("1992-11-25", "1992-02-15", "1992-11-25", "1992-02-15"))
    assert not acc.failures(acc.window("2024-01-01", "2024-03-01", "2024-01-01", "2024-03-01"))
    assert acc.failures(acc.window(None, None, "2024-01-01", "2024-03-01"))


def test_strict_full_run_fails_on_any_mismatch(tmp_path):
    repo = make_repo(tmp_path)
    args = ["--ledger", str(repo["ledger"]), "--data-dir", str(repo["data"]), "--all", "--strict"]
    assert acc.main(args) == 0
    led = json.loads(repo["ledger"].read_text())
    checked = [o for o in led["observations"] if o["document"].get("uri", "").endswith("finance_disclosures.json")]
    checked[0]["attributes"]["amount_chf"] = "999999"
    repo["ledger"].write_text(json.dumps(led))
    assert acc.main(args) == 1
    assert acc.main(args[:-1]) == 0  # without --strict a mismatch is reported, not fatal
