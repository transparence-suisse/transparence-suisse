import json

from st_rules import retraction

from conftest import write_json


def rules(vs):
    return [(v.file, v.line) for v in vs]


def test_real_ledger_is_well_formed(real_root):
    assert retraction.ledger_problems(retraction.load_ledger(real_root)) == []


def test_forbid_strings_come_from_the_ledger_not_from_python():
    src = open(retraction.__file__, encoding="utf-8").read()
    assert "kein Kanton" not in src and "11 of 15" not in src


def test_clean_repo_passes(mini):
    assert retraction.check(mini) == []


def test_case_insensitive_hit_in_readme_with_line(mini):
    (mini / "README.md").write_text("ok\nok\nTHE CHAMBER RATIFIES; THE COMMITTEE DECIDES.\n")
    vs = retraction.check(mini)
    assert rules(vs) == [("README.md", 3)]
    assert "chamber-ratifies-committee-decides" in vs[0].message


def test_page_and_data_hits(mini):
    (mini / "site/static").mkdir(parents=True)
    (mini / "site/static/x.html").write_text("<p>Kein Kanton offenlegt</p>")
    write_json(mini / "harvest/public/data/foo.json", {"t": "we found 11 of 15 cases"})
    files = sorted(v.file for v in retraction.check(mini))
    assert files == ["harvest/public/data/foo.json", "site/static/x.html"]


def test_v2_data_exemptions_honoured(mini):
    for name in ("leads", "refutations", "datapackage", "precedent", "cantonal_findings",
                 "slate_attribution"):
        write_json(mini / f"harvest/public/data/{name}.json", {"t": "no canton disclose"})
    assert retraction.check(mini) == []


def test_exemption_is_data_only_html_is_never_exempt(mini):
    (mini / "site/static").mkdir(parents=True)
    (mini / "site/static/leads.json.html").write_text("no canton disclose")
    (mini / "site/static/refutations.html").write_text("no canton disclose")
    assert len(retraction.check(mini)) == 2


def test_docs_merge_and_adrs_are_skipped_other_docs_are_not(mini):
    (mini / "docs/merge/inv.md").write_text("no canton disclose")
    (mini / "harvest/docs/decisions/0001.md").write_text("no canton disclose")
    (mini / "docs/guide.md").write_text("no canton disclose")
    (mini / "harvest/docs").mkdir(exist_ok=True)
    (mini / "harvest/docs/METHODOLOGY.md").write_text("fine\n11 of 15\n")
    (mini / "harvest/README.md").write_text("all 23 slates")
    got = {(v.file, v.line) for v in retraction.check(mini)}
    assert got == {("docs/guide.md", 1), ("harvest/docs/METHODOLOGY.md", 2),
                   ("harvest/README.md", 1)}


def test_quote_marker_opts_a_prose_line_out(mini):
    (mini / "README.md").write_text(
        "<!-- st-rules: quotes-retraction -->\nOnce we said 11 of 15 - wrong.\n"
        "Again 11 of 15.\n")
    assert rules(retraction.check(mini)) == [("README.md", 3)]


def test_malformed_ledger_is_reported(mini):
    p = mini / "harvest/scripts/data/retractions.json"
    doc = json.loads(p.read_text())
    doc["retractions"][0]["forbid"] = []
    p.write_text(json.dumps(doc))
    vs = retraction.check(mini)
    assert any("forbids nothing" in v.message for v in vs)


def test_real_repo_reports_known_prose_drift(real_root):
    """Pins current behaviour: harvest/README.md quotes retracted claims (to correct them)."""
    vs = retraction.check(real_root)
    assert all(v.rule == "retraction-forbid" for v in vs)
    # the ledger-driven data/page scan is clean on the real tree (v2's own test passes)
    assert not [v for v in vs if v.file.startswith("harvest/public")]


def test_legacy_harvest_pages_are_no_longer_scanned(mini):
    (mini / "harvest/public").mkdir(exist_ok=True)
    (mini / "harvest/public/old.html").write_text("no canton disclose")
    assert retraction.check(mini) == []


def test_built_site_pages_are_scanned(mini):
    (mini / "build/site").mkdir(parents=True)
    (mini / "build/site/index.html").write_text("no canton disclose")
    assert [v.file for v in retraction.check(mini)] == ["build/site/index.html"]


# Edges (added after a mutation-testing pass showed them untested).

def test_quote_marker_on_the_same_line(mini):
    (mini / "README.md").write_text("ok\nOnce: 11 of 15 <!-- st-rules: quotes-retraction -->\n")
    assert retraction.check(mini) == []


def test_quote_marker_never_exempts_published_pages_or_data(mini):
    (mini / "build/site").mkdir(parents=True)
    (mini / "build/site/index.html").write_text("<!-- st-rules: quotes-retraction -->\n11 of 15\n")
    write_json(mini / "harvest/public/data/foo.json", {"m": "st-rules: quotes-retraction 11 of 15"})
    assert sorted(v.file for v in retraction.check(mini)) == ["build/site/index.html", "harvest/public/data/foo.json"]


def test_at_most_three_hits_per_pattern_and_file(mini):
    (mini / "README.md").write_text("11 of 15\n" * 5)
    assert rules(retraction.check(mini)) == [("README.md", 1), ("README.md", 2), ("README.md", 3)]


def test_each_prose_file_is_scanned_once(mini):
    (mini / "harvest/README.md").write_text("11 of 15\n")
    assert rules(retraction.check(mini)) == [("harvest/README.md", 1)]


def _entry(i, why="x" * 41):
    return {"id": f"r{i}", "claimed": "c", "why_false": why, "retracted": "2026-01-01", "forbid": ["zzz"]}


def test_ledger_needs_more_than_five_entries_and_real_reasons():
    assert retraction.ledger_problems({"retractions": [_entry(i) for i in range(6)]}) == []
    assert retraction.ledger_problems({"retractions": [_entry(i) for i in range(5)]}) == ["ledger has 5 or fewer entries"]
    short = [_entry(i) for i in range(5)] + [_entry(9, why="x" * 40)]
    assert retraction.ledger_problems({"retractions": short}) == ["r9 does not say why it was false"]


def test_numbers_match_whole_numbers_only(mini):
    # "11 of 15" is forbidden in the mini ledger; "111 of 155" and "11 of 150" are other numbers
    write_json(mini / "harvest/public/data/foo.json", {"t": "111 of 155 rows; 11 of 150 rows"})
    assert retraction.check(mini) == []
    write_json(mini / "harvest/public/data/foo.json", {"t": "(11 of 15)"})
    assert [v.file for v in retraction.check(mini)] == ["harvest/public/data/foo.json"]
