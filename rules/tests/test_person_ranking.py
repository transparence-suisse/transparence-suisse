import pytest

from st_rules import person_ranking as pr

from conftest import write_json


def hits(doc):
    return {k: n for k, n in pr.find_hits(doc).items()}


# ---- true positives -------------------------------------------------------------

@pytest.mark.parametrize("rec,rk", [
    ({"person_number": 1, "influence_score": 0.9}, "influence_score"),
    ({"PersonNumber": 1, "riskLevel": "high"}, "riskLevel"),
    ({"politician_id": 7, "impact_rank": 3}, "impact_rank"),
    ({"name": "A B", "party": "X", "centrality": 0.2}, "centrality"),
    ({"first_name": "A", "last_name": "B", "anomaly_count": 4}, "anomaly_count"),
    ({"person_id": 1, "stats": {"rank": 2}}, "stats.rank"),
])
def test_flags_person_with_ranking(rec, rk):
    assert [k[1] for k in hits([rec])] == [rk]


def test_nested_person_in_wrapper_is_found():
    assert hits({"members": [{"person_number": 1, "score": 3}]})


# ---- false-positive analysis ----------------------------------------------------

def test_organisation_with_score_is_not_a_person():
    # organisations may carry whatever the (other) rules allow; name + canton is not a person
    assert not hits([{"name": "Economiesuisse", "canton": "ZH", "influence": 0.7}])
    assert not hits([{"uid": "CHE-1", "name": "ACME AG", "rank": 1}])


def test_person_without_ranking_key_is_fine():
    assert not hits([{"person_number": 1, "name": "A", "party": "X", "committee": "WAK-N"}])


def test_null_ranking_value_is_not_carried():
    assert not hits([{"person_number": 1, "risk_score": None}])


def test_substring_of_unrelated_word_is_not_a_ranking_token():
    # 'priskilla'/'embrace'/'scoreboard' style substrings must not match; tokens only
    assert not hits([{"person_number": 1, "prisk": 1, "terrace": 2, "discoreboard": 3}])
    assert not hits([{"person_number": 1, "rank_free": None}])


def test_ranking_in_nested_list_belongs_to_other_records():
    # a person's list of committees, each with a rank, is not the person being ranked here;
    # the committee record has no person identity so nothing is reported
    assert not hits([{"person_number": 1, "committees": [{"name": "WAK", "rank": 1}]}])


def test_aggregate_without_person_identity_is_fine():
    assert not hits({"summary": {"mean_score": 2, "n": 5}, "rows": [{"party": "X", "risk": 1}]})


def test_file_level_aggregation_and_line(tmp_path):
    p = write_json(tmp_path / "harvest/public/data/x.json",
                   [{"person_number": i, "risk_score": 1} for i in range(3)])
    vs = pr.check_file(p, tmp_path)
    assert len(vs) == 1 and "3 record(s)" in vs[0].message and vs[0].line == 4


def test_check_flags_unparseable_files(mini):
    # a file the rule cannot parse has not been checked: it fails the rule (it used to be skipped)
    (mini / "harvest/public/data/bad.json").write_text("{not json")
    assert [(v.file, v.line) for v in pr.check(mini)] == [("harvest/public/data/bad.json", 1)]


def test_real_repo_has_no_person_ranking(real_root):
    # The three person-linked scores (impact_rank, lobby_influence, party_loyalty_score)
    # were removed/renamed in WP7 (harvest ADR-0016). The published data must stay clean.
    assert pr.check(real_root) == []
