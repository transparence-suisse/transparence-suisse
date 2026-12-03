import json

from st_release import corrections as corr

RET = [
    {"id": "alpha", "claimed": "A is false", "why_false": "Because B is true, which is long enough here.",
     "retracted": "2026-01-01", "forbid": ["a is false"], "reintroduced_as": "again as C"},
    {"id": "beta", "claimed": "B", "why_false": "Another reason that is long enough to count.",
     "retracted": "2026-02-02", "forbid": ["bbb"]},
]


def test_render_lists_every_retraction_with_date_and_marks_quotes():
    md = corr.render(RET)
    assert corr.check(md, RET) == []
    assert "### alpha" in md and "Retracted: 2026-01-01" in md and "Reintroduced as: again as C" in md
    for line in md.splitlines():
        if line.startswith("- Claimed:") or line.startswith("- Why it is false:"):
            assert corr.MARKER in line
    assert "wp7-person-influence-scores-removed" in md
    assert "ADR-" not in md and "9d68618" not in md  # internal ids and commit hashes are not part of the prose


def test_check_reports_missing_and_duplicate_entries():
    md = corr.render(RET[:1])
    assert any("beta" in p for p in corr.check(md, RET))
    assert any("duplicate" in p for p in corr.check(md + "\n### alpha\n", RET))


def test_appended_corrections_survive_regeneration():
    first = corr.render(RET)
    edited = first.replace("None yet. Add entries as `### id`, then date, what, why, where.",
                           "### later-fix\n\n- Date: 2027-01-01\n- What: x\n")
    again = corr.render(RET, existing=edited)
    assert "### later-fix" in again and "None yet" not in again


def test_seeded_from_the_real_retraction_ledger():
    ret = corr.load_retractions()
    md = corr.render(ret)
    assert corr.check(md, ret) == []
    assert len(ret) >= 6
    assert json.loads(json.dumps(corr.MERGE_CORRECTIONS))  # plain data
