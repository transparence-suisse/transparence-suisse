import gzip
import json

import pytest

from st_rules import person_metrics as pm

from conftest import write_json


def hits(doc):
    return dict(pm.find_hits(doc))


@pytest.mark.parametrize("rec,key", [
    ({"person_number": 1, "group_alignment_rate": None}, "group_alignment_rate"),
    ({"politician_id": "a", "voting_attendance": 91}, "voting_attendance"),
    ({"first_name": "A", "last_name": "B", "loyalty": 90}, "loyalty"),
    ({"name": "A B", "party": "X", "rank_in_group": 3}, "rank_in_group"),
    ({"member": "Muster Anna", "faction": "X", "years_score": 1}, "years_score"),
])
def test_flags_person_record_with_metric(rec, key):
    assert list(hits({"rows": [rec]})) == [("person record", key)]


def test_flags_longest_standing_list_anywhere():
    assert list(hits({"longest_standing_access": [{"employer": "X AG"}]})) == [("ranked list", "longest_standing_access")]


def test_flags_leaderboard_lists_of_persons():
    doc = {"findings": {"members_in_the_most_groups": [{"member": "Muster Anna", "groups": 46}]}}
    assert list(hits(doc)) == [("ranked list", "members_in_the_most_groups")]
    assert list(hits({"top_members": []})) == [("ranked list", "top_members")]
    assert list(hits({"leaderboard": []})) == [("ranked list", "leaderboard")]


def test_flags_similarity_on_person_pairs():
    pair = {"a": "16.1", "b": "16.2", "a_by": "Muster Anna", "b_by": "Beispiel Hans", "similarity": 0.93}
    assert list(hits({"pairs": [pair]})) == [("person pair", "similarity")]
    pair2 = {"member_a": "X", "member_b": "Y", "jaccard": 0.5}
    assert list(hits([pair2])) == [("person pair", "jaccard")]


def test_similarity_without_person_pair_is_fine():
    assert not hits([{"a_text": "t1", "b_text": "t2", "similarity": 0.9}])
    assert not hits([{"a_by": "Fraktion X", "similarity": 0.9}])
    assert not hits({"groups_with_most_members": [{"group": "Pro X", "members": 12}]})


def test_organisation_records_are_fine():
    assert not hits([{"name": "Beispiel AG", "canton": "ZH", "rank": 1, "score": 2}])
    assert not hits([{"person_number": 1, "name": "A", "party": "X", "committee": "WAK-N"}])


def test_check_scans_json_and_gz(tmp_path):
    d = tmp_path / "harvest" / "public" / "data"
    write_json(d / "ok.json", [{"person_number": 1, "party": "X"}])
    write_json(d / "bad.json", [{"person_number": 1, "voting_attendance": 90}])
    (d / "bad2.json.gz").write_bytes(gzip.compress(json.dumps({"longest_standing_x": []}).encode()))
    assert [v.file for v in pm.check(tmp_path)] == [
        "harvest/public/data/bad.json", "harvest/public/data/bad2.json.gz"]


def test_extended_flags_named_person_pairs_with_a_number():
    pair = {"a_name": "Max Muster", "b_name": "Erika Beispiel", "agreement": 0.9, "shared": 40}
    assert hits([pair]) == {}
    assert list(dict(pm.find_hits([pair], extended=True))) == [("person pair", "a_name"), ("person pair", "b_name")]
    # two names without any number are not a score
    assert not dict(pm.find_hits([{"a_name": "Max Muster", "b_name": "Erika Beispiel"}], extended=True))
    # party-level rows are fine
    assert not dict(pm.find_hits([{"party_a": "P1", "party_b": "P2", "agreement": 0.9}], extended=True))


def test_extended_flags_tables_keyed_by_person_number():
    table = {str(1000 + i): {"authored": i, "cosigned": 2 * i} for i in range(6)}
    assert list(dict(pm.find_hits({"members": table}, extended=True))) == [("person table", "members")]
    assert not dict(pm.find_hits({"members": table}))          # harvest data: not applied
    sectors = {"finance": 4, "health": 2, "transport": 1, "media": 1, "energy": 1}
    assert not dict(pm.find_hits({"sectors": sectors}, extended=True))


def test_check_scans_core_data(tmp_path):
    c = tmp_path / "core" / "data"
    write_json(c / "voting.json", {"party_cohesion": [{"party": "P", "cohesion": 0.9}]})
    write_json(c / "legislative.json", {"sectors": {"finance": 3}, "authored_total": 5})
    assert pm.check(tmp_path) == []
    write_json(c / "bad_voting.json", {"x": [{"a_name": "Max Muster", "b_name": "Erika Beispiel", "agreement": 0.99}]})
    write_json(c / "bad_leg.json", {"members": {str(1000 + i): {"authored": i} for i in range(6)}})
    assert [(v.file) for v in pm.check(tmp_path)] == [
        "core/data/bad_leg.json", "core/data/bad_voting.json", "core/data/bad_voting.json"]


def test_real_data_is_clean(real_root):
    assert pm.check(real_root) == []


def test_extreme_list_of_person_rows_is_a_ranked_list():
    """longitudinal.json once listed the five members with the lowest participation per term."""
    from st_rules.person_metrics import find_hits
    doc = {"participation": {"47": {"members": 213, "median": 0.79, "lowest": [
        {"pid": "e924", "pn": 108, "faction": "RL", "cast": 129, "held": 972, "participation": 0.13}]}}}
    kinds = {k for k, _ in find_hits(doc)}
    assert "ranked list" in kinds and "person record" in kinds
    # the distribution alone is fine
    assert not find_hits({"participation": {"47": {"members": 213, "p10": 0.7, "median": 0.79}}})


def test_lowest_list_of_organisations_is_not_flagged():
    from st_rules.person_metrics import find_hits
    assert not find_hits({"lowest": [{"name": "Verband X", "canton": "BE", "share": 0.1}]})


# Edges of the detectors (added after a mutation-testing pass showed them untested).

def test_pair_needs_two_names_and_a_real_number():
    ext = lambda d: dict(pm.find_hits(d, extended=True))  # noqa: E731
    assert not ext([{"a_name": "Max Muster", "agreement": 0.9}])            # one name only
    assert not ext([{"a_name": "Max Muster", "b_name": "Erika Beispiel", "same_party": True}])  # bool is no number


def test_person_table_size_and_shape():
    ext = lambda d: dict(pm.find_hits(d, extended=True))  # noqa: E731
    four = {str(1000 + i): {"authored": i} for i in range(4)}
    five = {str(1000 + i): {"authored": i} for i in range(5)}
    assert not ext({"members": four})
    assert ext({"members": five}) == {("person table", "members"): 1}
    sectors = {s: {"bills": 3} for s in ["finance", "health", "transport", "media", "energy", "law"]}
    assert not ext({"sectors": sectors})                                      # not keyed by person numbers
    half = {**{str(1000 + i): {"authored": i} for i in range(3)}, **{str(2000 + i): i for i in range(3)}}
    assert ext({"members": half}) == {("person table", "members"): 1}         # half the rows are enough
    few = {**{str(1000 + i): {"authored": i} for i in range(2)}, **{str(2000 + i): i for i in range(4)}}
    assert not ext({"members": few})
    words = {str(1000 + i): {"name": "x"} for i in range(6)}
    assert not ext({"members": words})                                        # rows without numbers


def test_member_needs_a_party_to_be_a_person():
    assert not hits({"rows": [{"member": "Gruppe X", "score": 1}]})
    assert not hits({"rows": [{"party": "P", "cohesion_score": 0.9}]})


def test_hits_are_counted_per_key():
    rows = [{"person_number": i, "loyalty": 1} for i in range(3)]
    assert hits({"rows": rows}) == {("person record", "loyalty"): 3}


def test_person_tables_are_only_checked_in_core_data(tmp_path):
    table = {"members": {str(1000 + i): {"authored": i} for i in range(6)}}
    write_json(tmp_path / "harvest" / "public" / "data" / "t.json", table)
    assert pm.check(tmp_path) == []
    write_json(tmp_path / "core" / "data" / "t.json", table)
    assert [v.file for v in pm.check(tmp_path)] == ["core/data/t.json"]
