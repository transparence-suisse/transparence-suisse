import copy
import gzip
import json
import zipfile
from pathlib import Path

import pytest
from st_release import publish as pub

from release_fixture import (CLEAN_GIT, DIRTY_GIT, RULES_FAIL, RULES_OK, entity, finance_obs, make_repo, node)


def opts(tmp_path, repo, **kw):
    base = dict(version="v2026-12-01", out=tmp_path / "out", root=repo["root"], allowlist=repo["allow"],
                rules_runner=RULES_OK, git=CLEAN_GIT, n=5, seed=1, now="2026-12-01T00:00:00+00:00")
    base.update(kw)
    return pub.Options(**base)


# --------------------------------------------------------------------- hard denylist / allowlist
@pytest.mark.parametrize("rel", [
    "harvest/db/anything.json", "build/cache/lindas/x.json", ".env", "sub/.env.local", "a/credentials.json",
    "x/id.pem", "x/secrets.key", "data/raw/dump.json", "build/ledger.json", "../outside.json",
    "/etc/passwd", "x/store.sqlite", "x/y.duckdb", ".git/config", "harvest/db",
])
def test_denylist_blocks_paths(rel):
    assert pub.deny_reason(rel) is not None


@pytest.mark.parametrize("rel", ["data/measures/x.json", "harvest/public/data/politicians.json",
                                 "docs/gaps/README.md", "build/measures/a.json"])
def test_denylist_allows_ordinary_paths(rel):
    assert pub.deny_reason(rel) is None


@pytest.mark.parametrize("source", ["harvest/db/politicians.json", "build/cache/x.json", ".env",
                                    "build/ledger.json", "data/raw/x.json"])
def test_denied_source_cannot_be_allowlisted(tmp_path, source):
    repo = make_repo(tmp_path)
    entries = repo["entries"] + [{"source": source, "dest": "data/x.json", "origin": "repo", "reason": "oops"}]
    with pytest.raises(pub.AllowlistError, match="denied"):
        pub.validate_allowlist(entries, repo["root"], repo["build"])


def test_denied_dest_cannot_be_allowlisted(tmp_path):
    repo = make_repo(tmp_path)
    entries = repo["entries"] + [{"source": "docs/gaps/README.md", "dest": "build/cache/x.md",
                                  "origin": "repo", "reason": "oops"}]
    with pytest.raises(pub.AllowlistError, match="dest denied"):
        pub.validate_allowlist(entries, repo["root"], repo["build"])


def test_symlink_source_refused(tmp_path):
    repo = make_repo(tmp_path)
    (tmp_path / "private.json").write_text("{}")
    link = repo["root"] / "docs/link.md"
    link.symlink_to(tmp_path / "private.json")
    entries = repo["entries"] + [{"source": "docs/link.md", "dest": "docs/link.md", "origin": "repo", "reason": "x"}]
    with pytest.raises(pub.AllowlistError, match="symlink"):
        pub.validate_allowlist(entries, repo["root"], repo["build"])


def test_reason_required_no_globs_no_duplicates(tmp_path):
    repo = make_repo(tmp_path)
    good = repo["entries"][1]
    with pytest.raises(pub.AllowlistError, match="reason"):
        pub.validate_allowlist([{**good, "reason": " "}], repo["root"], repo["build"])
    with pytest.raises(pub.AllowlistError, match="globs"):
        pub.validate_allowlist([{**good, "source": "docs/*.md"}], repo["root"], repo["build"])
    with pytest.raises(pub.AllowlistError, match="duplicate"):
        pub.validate_allowlist([good, good], repo["root"], repo["build"])


def test_only_record_layer_and_reproducible_files_may_ship(tmp_path):
    repo = make_repo(tmp_path)
    layers, repro = pub.load_layers(repo["root"])
    lead = {"source": "harvest/public/data/leads.json", "dest": "data/harvest/leads.json",
            "origin": "repo", "reason": "x"}
    with pytest.raises(pub.AllowlistError, match="only 'record'"):
        pub.validate_allowlist([lead], repo["root"], repo["build"], layers, repro)
    notrepro = {"source": "harvest/public/data/participation.json", "dest": "data/harvest/participation.json",
                "origin": "repo", "reason": "x"}
    with pytest.raises(pub.AllowlistError, match="not reproducible"):
        pub.validate_allowlist([notrepro], repo["root"], repo["build"], layers, repro)
    pub.validate_allowlist([{**notrepro, "waiver": "reviewed by hand, see ADR"}],
                           repo["root"], repo["build"], layers, repro)


def test_shipped_allowlist_is_valid_against_the_real_repo():
    layers, repro = pub.load_layers(pub.REPO)
    entries = pub.load_allowlist()
    # build/ files may be absent in CI; validate only structure for those (existence is not checked)
    pub.validate_allowlist(entries, pub.REPO, pub.REPO / "build", layers, repro)
    assert all(e["reason"].strip() for e in entries)


# ------------------------------------------------------------------------------------ the bundle
def test_publish_bundle_is_exactly_the_allowlist_and_manifest_verifies(tmp_path):
    repo = make_repo(tmp_path)
    bundle = pub.publish(opts(tmp_path, repo))
    files = set(pub.list_files(bundle))
    assert files == {e["dest"] for e in repo["entries"]}
    mf = json.loads((bundle / "MANIFEST.json").read_text())
    assert mf["version"] == "v2026-12-01" and mf["git_commit"] == "abc123" and mf["dirty"] is False
    assert {f["path"] for f in mf["files"]} == files
    assert pub.verify_bundle(bundle) == []
    z = zipfile.ZipFile(tmp_path / "out" / "v2026-12-01.zip")
    assert set(z.namelist()) == {f"v2026-12-01/{p}" for p in files | {"MANIFEST.json"}}
    # nothing denied ever appears
    assert not [n for n in z.namelist() if pub.deny_reason(n.split("/", 1)[1])]


def test_bundle_root_carries_the_licence_and_the_manifest_lists_it(tmp_path):
    repo = make_repo(tmp_path)
    bundle = pub.publish(opts(tmp_path, repo))
    assert (bundle / "LICENSE.md").read_bytes() == (repo["root"] / "LICENSE.md").read_bytes()
    mf = json.loads((bundle / "MANIFEST.json").read_text())
    assert "LICENSE.md" in {f["path"] for f in mf["files"]}


def test_publish_refuses_a_bundle_without_the_licence(tmp_path):
    repo = make_repo(tmp_path)
    entries = [e for e in repo["entries"] if e["dest"] != "LICENSE.md"]
    repo["allow"].write_text(json.dumps({"version": 1, "entries": entries}), encoding="utf-8")
    with pytest.raises(pub.AllowlistError, match="LICENSE.md"):
        pub.publish(opts(tmp_path, repo))


def test_manifest_detects_tampering_and_extra_files(tmp_path):
    repo = make_repo(tmp_path)
    bundle = pub.publish(opts(tmp_path, repo))
    (bundle / "DATASHEET.md").write_text("changed")
    (bundle / "extra.txt").write_text("sneaked in")
    problems = pub.verify_bundle(bundle)
    assert any("checksum differs: DATASHEET.md" in p for p in problems)
    assert any("unlisted file: extra.txt" in p for p in problems)
    (bundle / "COVERAGE.json").unlink()
    assert any("missing: COVERAGE.json" in p for p in pub.verify_bundle(bundle))


def test_publish_is_deterministic(tmp_path):
    repo = make_repo(tmp_path)
    a = pub.publish(opts(tmp_path, repo, out=tmp_path / "a"))
    b = pub.publish(opts(tmp_path, repo, out=tmp_path / "b"))
    assert (a / "MANIFEST.json").read_bytes() == (b / "MANIFEST.json").read_bytes()
    assert (tmp_path / "a/v2026-12-01.zip").read_bytes() == (tmp_path / "b/v2026-12-01.zip").read_bytes()


def test_publish_refuses_when_rules_fail(tmp_path):
    repo = make_repo(tmp_path)
    with pytest.raises(pub.PreconditionError, match="publication rules failed"):
        pub.publish(opts(tmp_path, repo, rules_runner=RULES_FAIL))
    assert not (tmp_path / "out").exists()


def test_publish_refuses_dirty_tree_unless_allowed_and_records_it(tmp_path):
    repo = make_repo(tmp_path)
    with pytest.raises(pub.PreconditionError, match="not clean"):
        pub.publish(opts(tmp_path, repo, git=DIRTY_GIT))
    bundle = pub.publish(opts(tmp_path, repo, git=DIRTY_GIT, allow_dirty=True))
    mf = json.loads((bundle / "MANIFEST.json").read_text())
    assert mf["dirty"] is True and mf["allow_dirty"] is True and mf["dirty_files"]
    assert "development build" in (bundle / "DATASHEET.md").read_text()


def test_publish_refuses_invalid_envelope(tmp_path):
    repo = make_repo(tmp_path)
    p = repo["build"] / "measures/m1.json"
    d = json.loads(p.read_text())
    d["caveats"] = []
    p.write_text(json.dumps(d))
    with pytest.raises(pub.PreconditionError, match="does not validate"):
        pub.publish(opts(tmp_path, repo))


def test_publish_refuses_missing_correction_for_a_retraction(tmp_path):
    repo = make_repo(tmp_path)
    (repo["root"] / "docs/CORRECTIONS.md").write_text("# Corrections\n")
    with pytest.raises(pub.PreconditionError, match="correction log incomplete"):
        pub.publish(opts(tmp_path, repo))


def test_publish_refuses_retracted_sentence_in_shipped_prose(tmp_path):
    repo = make_repo(tmp_path)
    (repo["root"] / "docs/gaps/README.md").write_text("The toy register lists everybody.\n")
    with pytest.raises(pub.PreconditionError, match="retracted sentence"):
        pub.publish(opts(tmp_path, repo))


def test_publish_refuses_bad_version(tmp_path):
    repo = make_repo(tmp_path)
    with pytest.raises(pub.PreconditionError, match="version"):
        pub.publish(opts(tmp_path, repo, version="latest"))


def test_publish_never_copies_a_denied_file_even_if_listed(tmp_path):
    repo = make_repo(tmp_path)
    (repo["root"] / ".env").write_text("TOKEN=1")
    entries = repo["entries"] + [{"source": ".env", "dest": "data/env.txt", "origin": "repo", "reason": "oops"}]
    repo["allow"].write_text(json.dumps({"entries": entries}))
    with pytest.raises(pub.AllowlistError, match="denied"):
        pub.publish(opts(tmp_path, repo))
    assert not (tmp_path / "out/v2026-12-01").exists()


def test_coverage_counts_come_from_the_exported_ledger(tmp_path):
    repo = make_repo(tmp_path)
    bundle = pub.publish(opts(tmp_path, repo))
    cov = json.loads((bundle / "COVERAGE.json").read_text())
    assert cov["ledger"]["observations"] == 3 and cov["ledger"]["entity_observations"] == 2
    assert cov["ledger"]["by_source"]["efk_political_finance"]["observations"] == 3
    ds = (bundle / "DATASHEET.md").read_text()
    assert "3 observations" in ds and "Known gaps and limits" in ds
    assert "MERGE_PLAN" not in ds and "audit_orgmatch" not in ds and "ADR-" not in ds  # no quotes of planning documents
    assert "no cross-source organisation links are published" in ds
    assert "Reporting an error" in ds and "Ethics rules" in ds


# -------------------------------------------------------------------------------- public export
def ledger_of(*obs, ents=()):
    return {"version": "0.0.1", "entity_observations": list(ents), "observations": list(obs)}


def test_export_drops_raw_but_keeps_provenance():
    o = finance_obs(1, "sha")
    out, stats = pub.public_ledger(ledger_of(o))
    got = out["observations"][0]
    assert "raw" not in got and stats["raw_payloads_dropped"] == 1
    d = got["document"]
    assert d["uri"] and d["content_sha256"] == "sha" and d["retrieved_at"] and d["source_record_id"] == "contribution/1"
    assert got["source_id"] == "efk_political_finance"


def test_export_excludes_fuzzy_tier_links():
    fuzzy_attr = finance_obs(1, "s", id="f1", attributes={"link_tier": "fuzzy", "amount_chf": "1"})
    fuzzy_node = finance_obs(1, "s", id="f2", subject=node("COMPANY", "X AG", {"org_link": {"tier": "Fuzzy"}}))
    fuzzy_nested = finance_obs(1, "s", id="f3", attributes={"x": [{"match_tier": "fuzzy"}]})
    exact = finance_obs(1, "s", id="ok1", attributes={"link_tier": "exact"})
    mixed = finance_obs(1, "s", id="ok2", subject=node("COMPANY", "Y AG", {"links": [
        {"target": "A", "tier": "fuzzy"}, {"target": "B", "tier": "uid"}], "kind": "k"}))
    fuzzy_entity = {**entity(1, "s"), "id": "e-f"}
    fuzzy_entity["node"] = node("COMPANY", "Z", {"link_tier": "fuzzy"})
    out, stats = pub.public_ledger(ledger_of(fuzzy_attr, fuzzy_node, fuzzy_nested, exact, mixed,
                                             ents=[fuzzy_entity]))
    ids = {o["id"] for o in out["observations"]}
    assert ids == {"ok1", "ok2"}
    assert stats["dropped_fuzzy_observations"] == 3 and stats["dropped_fuzzy_entities"] == 1
    kept = next(o for o in out["observations"] if o["id"] == "ok2")["subject"]["attributes"]
    assert kept["links"] == [{"target": "B", "tier": "uid"}] and kept["kind"] == "k"
    assert stats["fuzzy_link_annotations_removed"] == 1
    assert "fuzzy" not in json.dumps(out).lower()
    assert out["entity_observations"] == []


def test_export_pseudonymous_donor_keeps_only_the_pseudonym():
    o = finance_obs(0, "s")
    out, stats = pub.public_ledger(ledger_of(o))
    s = out["observations"][0]["subject"]
    assert s["label"] == "individual:0123456789ab"
    assert s["attributes"] == {"pseudonymous": "true", "donor_type": "natural"}  # place dropped
    assert stats["pseudonymised_nodes"] == 1 and stats["pseudonymised_node_mentions"] == 1


def test_pseudonymised_donors_are_counted_distinct_and_as_mentions():
    """The same pseudonym on several observations is one donor: the datasheet's count is distinct donors, and the
    number of times they are mentioned is stated separately."""
    base = finance_obs(0, "s")
    obs = [{**base, "id": f"dup-{i}"} for i in range(3)]
    out, stats = pub.public_ledger(ledger_of(*obs))
    labels = {o["subject"]["label"] for o in out["observations"]}
    assert stats["pseudonymised_nodes"] == len(labels) == 1
    assert stats["pseudonymised_node_mentions"] == 3


def test_export_drops_pseudonymous_donor_with_a_real_name():
    o = finance_obs(0, "s", subject=node("PSEUDONYMOUS_DONOR", "Hans Muster", {"pseudonymous": "true"}))
    out, stats = pub.public_ledger(ledger_of(o))
    assert out["observations"] == [] and stats["dropped_bad_pseudonym"] == 1


def test_export_badge_sources_keep_only_the_sponsoring_member():
    ok = finance_obs(1, "s", id="ok", source_id="parl_access_register", predicate="SPONSORS_ACCESS_FOR",
                     subject=node("PERSON", "Max Muster"), object=node("ORGANIZATION", "Verband X"))
    holder_obj = finance_obs(1, "s", id="obj", source_id="parl_access_register", predicate="SPONSORS_ACCESS_FOR",
                             subject=node("ORGANIZATION", "Verband X"), object=node("PERSON", "Holder Name"))
    other_pred = finance_obs(1, "s", id="pred", source_id="internet_archive", predicate="MEMBER_OF",
                             subject=node("PERSON", "Max Muster"), object=node("ORGANIZATION", "Verband X"))
    ent = {**entity(1, "s"), "source_id": "parl_access_register", "id": "e"}
    ent["node"] = node("PERSON", "Holder Name")
    out, stats = pub.public_ledger(ledger_of(ok, holder_obj, other_pred, ents=[ent]))
    assert [o["id"] for o in out["observations"]] == ["ok"] and out["entity_observations"] == []
    assert stats["dropped_barred_person_source"] == 3


def test_export_pseudonymous_person_keeps_only_the_pseudonym():
    good = finance_obs(1, "s", id="g", subject=node("PERSON", "individual:0123456789ab",
                                                    {"pseudonymous": "true", "canton": "BE"}))
    bad = finance_obs(1, "s", id="b", subject=node("PERSON", "Hans Muster", {"pseudonymous": "true"}))
    out, _ = pub.public_ledger(ledger_of(good, bad))
    assert [o["id"] for o in out["observations"]] == ["g"]
    assert out["observations"][0]["subject"]["attributes"] == {"pseudonymous": "true"}


def test_gz_export_is_deterministic(tmp_path):
    pub.write_gz_json({"a": [1, 2]}, tmp_path / "a.gz")
    pub.write_gz_json({"a": [1, 2]}, tmp_path / "b.gz")
    assert (tmp_path / "a.gz").read_bytes() == (tmp_path / "b.gz").read_bytes()
    assert json.loads(gzip.open(tmp_path / "a.gz").read()) == {"a": [1, 2]}


def test_input_ledger_is_not_mutated():
    o = finance_obs(0, "s")
    before = copy.deepcopy(o)
    pub.public_ledger(ledger_of(o))
    assert o == before


# -------------------------------------------------------------------------------- retraction text
def test_retraction_hits_respect_marker():
    ret = [{"id": "r", "forbid": ["lists everybody"]}]
    assert pub.retraction_hits("It lists everybody.", ret)
    assert not pub.retraction_hits("It lists everybody. <!-- st-rules: quotes-retraction -->", ret)
    assert not pub.retraction_hits("<!-- st-rules: quotes-retraction -->\nit LISTS EVERYBODY", ret)
    assert pub.retraction_hits("ok\nIt lists everybody.", ret)


def test_shipped_documents_cite_only_files_that_ship():
    """A document in the bundle may point readers only to data they can get: harvest files of the record layer
    and measurement files that are in the bundle (the kit once cited two lead files nobody could open)."""
    import re
    entries = pub.load_allowlist()
    layers, _ = pub.load_layers(pub.REPO)
    measures = {Path(e["dest"]).name for e in entries if e.get("dest", "").startswith("data/measures/")}
    docs = [e["source"] for e in entries if e.get("origin") == "repo" and e["source"].endswith(".md")]
    assert docs
    bad = []
    for d in docs:
        text = (pub.REPO / d).read_text(encoding="utf-8")
        # the correction log's "Where:" lines record which files a correction changed, retired ones included
        cited = [] if d == "docs/CORRECTIONS.md" else re.findall(r"harvest/public/data/([\w.-]+\.json(?:\.gz)?)", text)
        for f in cited:
            if layers.get(f) != "record":
                bad.append(f"{d}: harvest file {f} is layer {layers.get(f)!r}, not published")
        for f in re.findall(r"Messdatei `([\w.-]+\.json)`", text):
            if f not in measures:
                bad.append(f"{d}: measurement file {f} is not in the bundle")
    assert not bad, "\n".join(bad)
