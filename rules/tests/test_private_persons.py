import pytest

from st_rules import private_persons as pp

from conftest import write_json


def reasons(doc):
    return list(pp.find_hits(doc))


# ---- true positives -------------------------------------------------------------

@pytest.mark.parametrize("doc", [
    {"holders": ["A B"]},
    {"rows": [{"guest": "A B"}]},
    {"pass_holder": "A B"},
    {"holder": "A B", "type": "personal_staff"},
    {"holder": "A B"},
    {"holder": "A B", "type": "interest_representative"},   # no exemption: one register only
    {"secretariat": {"name": "A B", "email_domain": "x.ch"}},
    {"staff": [{"name": "A B"}]},
    {"contact": {"name": "A B"}},
    {"email": "max.beispiel@example.org"},
    {"secretariat": {"email": "erika.beispiel@example.org"}},
    {"name": "Muster Hans", "email": "muster.hans@example.org"},
    {"name": "Hans Muster", "email": "hansmuster@example.org"},
])
def test_flags(doc):
    assert reasons(doc)


# ---- false-positive analysis ----------------------------------------------------

@pytest.mark.parametrize("doc", [
    {"holders_count": 3},                                   # counts are fine
    {"holders": []}, {"holders": None}, {"guest": None},
    {"holder": None, "holder_withheld": "personal staff"},   # v2 withholding
    {"holder": None, "type": "interest_representative",
     "holder_withheld": "interest representative (named in one register only; ADR-0008)"},
    {"secretariat": {"email_domain": "x.ch", "host_organisation": "Pro Senectute"}},
    {"secretariat": {"name": None}},
    {"name": "Economiesuisse"},                              # name outside a person container
    {"members": [{"name": "A B"}]},
    {"email": "info@verband.ch"},
    {"email": "public.affairs@verband.ch"},
    {"email": "office.bern@verband.ch"},
    {"email": "secretariat@verband.ch"},
    {"email": None},
    {"emailing": "hans.muster@example.org"},                        # not the `email` key
])
def test_clean(doc):
    assert not reasons(doc)


def test_personal_local_part():
    assert pp.personal_local_part("anna.beispiel@example.org")
    assert pp.personal_local_part("hmuster@example.org", "Hans Muster") is False  # one token only
    assert pp.personal_local_part("hansmuster@example.org", "Muster Hans")
    assert not pp.personal_local_part("info@example.org")
    assert not pp.personal_local_part("kontakt.bern@example.org")


def test_file_level_aggregation_and_line(tmp_path):
    p = write_json(tmp_path / "harvest/public/data/x.json", [{"holders": ["a"]}, {"holders": ["b"]}])
    vs = pp.check_json(p, tmp_path)
    assert len(vs) == 1 and vs[0].message.startswith("2 occurrence(s)") and vs[0].line == 3


def test_html_personal_email(tmp_path):
    p = tmp_path / "site/static/a.html"
    p.parent.mkdir(parents=True)
    p.write_text("<p>write to hans.muster@example.org or info@example.org</p>")
    vs = pp.check_html(p, tmp_path)
    assert len(vs) == 1 and "1 personal" in vs[0].message
    p.write_text("<p>info@example.org</p>")
    assert pp.check_html(p, tmp_path) == []


def test_check_walks_data_and_pages(mini):
    write_json(mini / "harvest/public/data/a.json", {"secretariat": {"name": "A B"}})
    (mini / "site/static").mkdir(parents=True)
    (mini / "site/static/b.html").write_text("max.muster@example.org")
    vs = pp.check(mini)
    assert {v.file for v in vs} == {"harvest/public/data/a.json", "site/static/b.html"}
    assert all(v.rule == "private-persons" for v in vs)


def test_check_flags_unparseable_files(mini):
    # a file the rule cannot parse has not been checked: it fails the rule (it used to be skipped)
    (mini / "harvest/public/data/bad.json").write_text("{not json")
    assert [(v.file, v.line) for v in pp.check(mini)] == [("harvest/public/data/bad.json", 1)]


def test_real_repo_names_no_private_individuals(real_root):
    assert pp.check(real_root) == []


# Edges (added after a mutation-testing pass showed them untested).

def test_local_part_edges():
    assert pp.personal_local_part("@example.org") is False
    assert pp.personal_local_part("maxmey@example.org", "Max Mey")           # three-letter name parts count
    assert pp.personal_local_part("info.mueller@example.org") is False      # one generic part is enough
    assert pp.personal_local_part("mueller.info@example.org") is False


@pytest.mark.parametrize("v", [0, False, None, "", [], {}])
def test_empty_holder_values_are_fine(v):
    assert reasons({"holders": v, "holder": v}) == []


def test_html_reports_the_first_personal_address(tmp_path):
    p = tmp_path / "site/static/a.html"
    p.parent.mkdir(parents=True)
    p.write_text("<p>info@example.org</p>\n<p>anna.beispiel@example.org</p>\n\n<p>hans.muster@example.org</p>\n")
    vs = pp.check_html(p, tmp_path)
    assert len(vs) == 1 and vs[0].line == 2 and vs[0].message.startswith("2 personal")
