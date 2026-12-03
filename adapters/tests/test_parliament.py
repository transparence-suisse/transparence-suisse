"""Parliament adapters against small slices of the real harvested files (no fabricated data)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sl_schema import NodeType, Predicate
from sl_schema.vocab import validate_edge_types

from st_adapters.base import HARVEST_DATA, REGISTRY
from st_adapters.cli import load_all

N = 40
NAMES = (
    "parliament_members parliament_committees parliament_factions parliament_interests "
    "parliament_mandates parliament_occupations parl_groups parl_access cantonal_interests"
).split()
LIST_KEYS = {
    "parl_groups.json": "groups",
    "badges.json": "members",
    "badge_history.json": "relationships",
    "cantonal_interests.json": "declarations",
}


def _slice(name: str, out: Path) -> None:
    doc = json.loads((HARVEST_DATA / name).read_text(encoding="utf-8"))
    key = LIST_KEYS.get(name)
    if key:
        doc[key] = doc[key][:N]
    else:
        # politicians stay complete so uuid / name lookups resolve; the rest are sliced
        doc = doc if name == "politicians.json" else doc[:N]
    (out / name).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")


@pytest.fixture(scope="module")
def slice_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    load_all()
    out = tmp_path_factory.mktemp("slice")
    for n in NAMES:
        for f in REGISTRY[n].inputs:
            if not (out / f).exists():
                _slice(f, out)
    return out


@pytest.fixture(scope="module")
def results(slice_dir: Path):
    return {n: REGISTRY[n].run(slice_dir) for n in NAMES}


def test_registered():
    load_all()
    assert set(NAMES) <= set(REGISTRY)


def test_counts_plausible(results):
    r = results
    assert len(r["parliament_members"].entities) > 200
    assert len(r["parliament_committees"].observations) > 20
    assert len(r["parliament_factions"].observations) + sum(r["parliament_factions"].skipped.values()) == N
    assert len(r["parliament_interests"].observations) >= N - 5
    assert len(r["parliament_mandates"].observations) == N
    assert 0 < len(r["parliament_occupations"].observations) <= N
    assert sum(r["parliament_occupations"].skipped.values()) + len(r["parliament_occupations"].observations) == N
    assert len(r["parl_groups"].entities) == N
    assert len(r["parl_groups"].observations) > N
    assert len(r["parl_access"].observations) > 20
    assert len(r["cantonal_interests"].observations) == N


def test_all_edges_valid_and_documented(results):
    for name, res in results.items():
        for o in res.observations:
            validate_edge_types(o.predicate, o.subject.type, o.object.type)
            assert o.document.content_sha256, name
            assert o.document.source_record_id, name
            assert o.document.source_id == o.source_id
        for e in res.entities:
            assert e.document.content_sha256, name
            assert e.document.source_record_id, name


def test_person_keys_use_parliament_scheme(results):
    for res in (results["parliament_members"], results["parliament_interests"]):
        for o in res.observations:
            assert o.subject.type is NodeType.PERSON
            assert o.subject.source_key_scheme == "parliament/PersonNumber"


def test_interest_predicates_and_paid(results):
    obs = results["parliament_interests"].observations
    assert {o.predicate for o in obs} <= {
        Predicate.BOARD_MEMBER_OF, Predicate.HAS_MANDATE_IN, Predicate.CONSULTANT_FOR,
        Predicate.MEMBER_OF, Predicate.SHAREHOLDER_OF,
    }
    assert all(o.attributes["paid"] in ("true", "false") for o in obs)


def test_occupations_and_history_use_declared_dates(results):
    occ = results["parliament_occupations"].observations
    assert all(o.predicate is Predicate.EMPLOYED_BY for o in occ)
    assert any(o.validity.valid_from for o in occ)
    hist = [o for o in results["parl_access"].observations if o.source_id == "internet_archive"]
    assert hist and all(o.validity.valid_from and o.validity.valid_to for o in hist)


def test_access_never_names_pass_holders(results, slice_dir):
    res = results["parl_access"]
    assert not res.entities
    assert all(o.predicate is Predicate.SPONSORS_ACCESS_FOR for o in res.observations)
    assert all(o.object.type is NodeType.ORGANIZATION for o in res.observations)
    assert all(not o.raw for o in res.observations)
    sources = {o.source_id for o in res.observations}
    assert sources == {"parl_access_register", "internet_archive"}
    # no named holder exists in the input files at all (ADR-0008: one register only)
    cur = json.loads((slice_dir / "badges.json").read_text(encoding="utf-8"))
    for m in cur["members"]:
        for b in m["badges"]:
            assert b.get("holder") is None, "badges.json names a pass holder"
            assert b.get("holder_withheld")
    his = json.loads((slice_dir / "badge_history.json").read_text(encoding="utf-8"))
    for r in his["relationships"]:
        assert "holders" not in r and "holder" not in r
        assert isinstance(r.get("holders_count"), int)
    # no PERSON object/entity originates from badge sources; the only PERSON is the sponsoring member
    assert all(e.node.type is not NodeType.PERSON for e in res.entities)
    assert all(o.object.type is not NodeType.PERSON for o in res.observations)
    assert all(o.subject.type is NodeType.PERSON for o in res.observations)  # the member, a public office-holder


def test_group_secretariat_has_no_person_data(results):
    sec = [o for o in results["parl_groups"].observations if o.predicate is Predicate.PROVIDES_SECRETARIAT]
    assert sec
    assert all("@" not in o.model_dump_json() for o in sec)


def test_cantonal_source_and_nodes(results):
    for o in results["cantonal_interests"].observations:
        assert o.source_id == "cantonal_interest_registers"
        assert o.subject.type is NodeType.PERSON
        assert o.subject.attributes["canton"] in ("BS", "BL", "BE")


@pytest.mark.parametrize("name", NAMES)
def test_idempotent(name, slice_dir, results):
    again = REGISTRY[name].run(slice_dir)
    first = results[name]
    assert [o.content_key() for o in again.observations] == [o.content_key() for o in first.observations]
    assert [e.content_key() for e in again.entities] == [e.content_key() for e in first.entities]
    assert again.skipped == first.skipped


def _former_doc(*rows: dict) -> dict:
    return {"members": list(rows)}


def test_former_members_adapter_emits_keyed_politician_entities(tmp_path: Path) -> None:
    load_all()
    (tmp_path / "former_members.json").write_text(json.dumps(_former_doc(
        {"person_number": 900, "name": "Fridez Pierre-Alain", "first_name": "Pierre-Alain",
         "last_name": "Fridez", "council": "Nationalrat", "canton": "JU", "faction": "S",
         "from": "2011-12-05", "to": "2023-11-30"},
    )), encoding="utf-8")
    res = REGISTRY["parliament_former_members"].run(tmp_path)
    (e,) = res.entities
    assert e.node.type is NodeType.PERSON
    assert (e.node.source_key_scheme, e.node.source_key) == ("parliament/PersonNumber", "900")
    assert e.node.attributes["context"] == "POLITICIAN"
    assert e.node.attributes["council"] == "Nationalrat"
    assert str(e.validity.valid_from) == "2011-12-05"


def _rel(member: str, first: str, last: str) -> dict:
    return {"member": member, "faction": "S", "employer": "Org", "first": first, "last": last, "snapshots": 2}


def _stint(pn: int, a: str, b: str | None) -> dict:
    return {"person_number": pn, "name": "Meyer Eva", "first_name": "Eva", "last_name": "Meyer",
            "from": a, "to": b}


def _access_dir(tmp_path: Path, with_former: bool) -> Path:
    (tmp_path / "politicians.json").write_text("[]", encoding="utf-8")
    (tmp_path / "badges.json").write_text(json.dumps(
        {"register_date": "01.01.2020", "chamber": "NR", "members": []}), encoding="utf-8")
    (tmp_path / "badge_history.json").write_text(json.dumps({"relationships": [
        _rel("Fridez Pierre-Alain", "2017-01-01", "2019-01-01"),   # anchors
        _rel("Fridez Pierre-Alain", "2024-06-01", "2025-01-01"),   # outside the term
        _rel("Meyer Eva", "2017-01-01", "2019-01-01"),             # two PersonNumbers
        _rel("Unknown Nobody", "2017-01-01", "2019-01-01"),
    ]}), encoding="utf-8")
    if with_former:
        (tmp_path / "former_members.json").write_text(json.dumps(_former_doc(
            {"person_number": 900, "name": "Fridez Pierre-Alain", "first_name": "Pierre-Alain",
             "last_name": "Fridez", "from": "2011-12-05", "to": "2023-11-30"},
            _stint(901, "2000-01-01", "2020-01-01"), _stint(902, "2010-01-01", None),
        )), encoding="utf-8")
    return tmp_path


def test_access_history_anchors_former_members_by_name_and_period(tmp_path: Path) -> None:
    load_all()
    res = REGISTRY["parl_access"].run(_access_dir(tmp_path, True))
    subj = [(o.subject.label, o.subject.source_key) for o in res.observations]
    assert subj == [
        ("Pierre-Alain Fridez", "900"),
        ("Fridez Pierre-Alain", None),
        ("Meyer Eva", None),
        ("Unknown Nobody", None),
    ]
    assert dict(res.skipped) == {
        "history sponsor stays label-only: period_mismatch": 1,
        "history sponsor stays label-only: ambiguous_name": 1,
        "history sponsor stays label-only: no_name_match": 1,
    }


def test_access_history_without_former_members_file_is_unchanged(tmp_path: Path) -> None:
    load_all()
    res = REGISTRY["parl_access"].run(_access_dir(tmp_path, False))
    assert all(o.subject.source_key is None for o in res.observations)
    assert not res.skipped
