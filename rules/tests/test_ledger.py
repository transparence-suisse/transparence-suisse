import json
from datetime import UTC, datetime

import pytest

pytest.importorskip("sl_provenance")
from sl_provenance import DocumentRef, EntityObservation, ExtractionMethod, Observation, ObservedNode
from sl_schema import NodeType, Predicate

from st_rules import ledger, cli


def doc(src="parliament_odata", rid="r1", sha="a" * 64):
    return DocumentRef(source_id=src, uri="https://x/" + rid, source_record_id=rid,
                       content_sha256=sha, retrieved_at=datetime(2026, 1, 1, tzinfo=UTC))


def person(label="Anna Muster", **kw):
    return ObservedNode(type=NodeType.PERSON, label=label, **kw)


def org(label="ACME AG"):
    return ObservedNode(type=NodeType.ORGANIZATION, label=label)


def obs(sub, obj, *, src="parliament_odata", predicate=Predicate.BOARD_MEMBER_OF, rid="r1", sha="a" * 64):
    return Observation(source_id=src, document=doc(src, rid, sha), predicate=predicate,
                       subject=sub, object=obj, extraction_method=ExtractionMethod.API_STRUCTURED,
                       confidence=0.9)


def snap(tmp_path, observations=(), entities=()):
    p = tmp_path / "ledger.json"
    p.write_text(json.dumps({
        "version": "0.0.1",
        "entity_observations": [e.model_dump(mode="json") for e in entities],
        "observations": [o.model_dump(mode="json") for o in observations],
    }))
    return p


def msgs(vs):
    return [v.message for v in vs]


def test_valid_ledger_passes(tmp_path, real_root):
    p = snap(tmp_path, [obs(person(), org())])
    assert ledger.check(p, real_root) == []


def test_unknown_source(tmp_path, real_root):
    o = obs(person(), org()).model_dump(mode="json")
    o["source_id"] = "nope"
    o["document"]["source_id"] = "nope"
    p = tmp_path / "l.json"
    p.write_text(json.dumps({"observations": [o]}))
    assert any("source registry" in m for m in msgs(ledger.check(p, real_root)))


def test_missing_content_hash(tmp_path, real_root):
    p = snap(tmp_path, [obs(person(), org(), sha="")])
    raw = json.loads(p.read_text())
    raw["observations"][0]["document"]["content_sha256"] = None
    p.write_text(json.dumps(raw))
    assert any("content_sha256 missing" in m for m in msgs(ledger.check(p, real_root)))


def test_invalid_edge_types(tmp_path, real_root):
    p = snap(tmp_path, [obs(org(), person())])  # org BOARD_MEMBER_OF person
    assert any("Invalid edge" in m for m in msgs(ledger.check(p, real_root)))


@pytest.mark.parametrize("src", ["parl_access_register", "internet_archive"])
def test_person_from_forbidden_source(tmp_path, real_root, src):
    e = EntityObservation(source_id=src, document=doc(src), node=person(),
                          extraction_method=ExtractionMethod.API_STRUCTURED, confidence=0.9)
    p = snap(tmp_path, entities=[e])
    assert any("forbidden" in m for m in msgs(ledger.check(p, real_root)))


def test_organisation_from_access_register_is_fine(tmp_path, real_root):
    e = EntityObservation(source_id="parl_access_register", document=doc("parl_access_register"),
                          node=org(), extraction_method=ExtractionMethod.API_STRUCTURED, confidence=0.9)
    assert ledger.check(snap(tmp_path, entities=[e]), real_root) == []


def test_pseudonymous_person_rules(tmp_path, real_root):
    good = person("individual:0123456789ab", attributes={"pseudonymous": "true"})
    bad_attrs = person("individual:0123456789ab",
                       attributes={"pseudonymous": "true", "employer": "ACME"})
    bad_label = person("Anna Muster", attributes={"pseudonymous": "true"})
    bad_key = person("individual:0123456789ab", attributes={"pseudonymous": "true"},
                     source_key="42", source_key_scheme="parliament/PersonNumber")
    for i, node in enumerate([bad_attrs, bad_label, bad_key]):
        e = EntityObservation(source_id="efk_political_finance", document=doc("efk_political_finance", f"e{i}"),
                              node=node, extraction_method=ExtractionMethod.API_STRUCTURED,
                              confidence=0.9)
        vs = ledger.check(snap(tmp_path, entities=[e]), real_root)
        assert vs, f"case {i} not flagged"
    e = EntityObservation(source_id="efk_political_finance", document=doc("efk_political_finance"),
                          node=good, extraction_method=ExtractionMethod.API_STRUCTURED, confidence=0.9)
    assert ledger.check(snap(tmp_path, entities=[e]), real_root) == []


def test_duplicate_content_key(tmp_path, real_root):
    a = obs(person(), org())
    b = obs(person(), org())
    assert a.content_key() == b.content_key() and a.id != b.id
    assert any("duplicate content key" in m for m in msgs(ledger.check(snap(tmp_path, [a, b]), real_root)))


def test_cli_ledger_flag_sets_exit_code(tmp_path, real_root, capsys):
    p = snap(tmp_path, [obs(org(), person())])
    assert cli.main(["check", "--root", str(real_root), "--ledger", str(p)]) == 1
    assert "ledger-integrity" in capsys.readouterr().out


def test_sponsoring_member_from_badge_source_is_fine(tmp_path, real_root):
    from sl_provenance import Observation
    from sl_schema import Predicate
    o = Observation(source_id="internet_archive", document=doc("internet_archive"),
                    predicate=Predicate.SPONSORS_ACCESS_FOR,
                    subject=person("Anna Beispiel", source_key="4242",
                                   source_key_scheme="parliament/PersonNumber"),
                    object=org(), extraction_method=ExtractionMethod.RULE_BASED,
                    confidence=0.8)
    assert ledger.check(snap(tmp_path, observations=[o]), real_root) == []
