import pytest
from sl_schema import NodeType, Predicate
from sl_schema.vocab import validate_edge_types

from st_adapters.base import HARVEST_DATA, REGISTRY
from st_adapters.cli import load_all

load_all()
NAMES = ("fedlex_consultations", "consultation_participation",
         "consultation_respondents", "historic_consultations")


@pytest.fixture(scope="module")
def results():
    return {n: REGISTRY[n].run(HARVEST_DATA) for n in NAMES}


def _consultations(res):
    return [e for e in res.entities if e.node.type is NodeType.CONSULTATION]


def _rows():
    import json
    return json.loads((HARVEST_DATA / "consultations.json").read_text(encoding="utf-8"))


def test_modern_count_reproduces(results):
    # every row of the harvest file becomes one consultation (counts follow the monthly refresh)
    assert len(_consultations(results["fedlex_consultations"])) == len(_rows()) > 2500


def test_historic_count_reproduces(results):
    assert len(_consultations(results["historic_consultations"])) == 569


def test_modern_dated_window_count(results):
    dated = [e for e in _consultations(results["fedlex_consultations"]) if e.validity.valid_from]
    # rows with both dates get a validity window, except those whose end is before their start
    # (2 in December 2026). The structure file's with_dated_window applies its own extra filter.
    both = [r for r in _rows() if r.get("start") and r.get("end")]
    assert len(dated) == sum(1 for r in both if r["end"] >= r["start"]) > 2500


@pytest.mark.parametrize("name", NAMES)
def test_edges_valid(results, name):
    obs = results[name].observations
    assert obs
    for o in obs:
        validate_edge_types(o.predicate, o.subject.type, o.object.type)


def test_predicates_and_types(results):
    part = results["consultation_participation"].observations
    assert {o.predicate for o in part} == {Predicate.INVITED_TO}
    assert {o.subject.type for o in part} <= {NodeType.AGENCY, NodeType.PARTY, NodeType.ORGANIZATION}
    assert any(o.subject.attributes.get("kind") == "canton" for o in part)
    resp = results["consultation_respondents"].observations
    assert {o.predicate for o in resp} == {Predicate.RESPONDED_TO}
    assert all(o.object.source_key_scheme == "fedlex/consultation" for o in part + resp)


def test_heading_fragments_skipped(results):
    part = results["consultation_participation"]
    assert part.skipped["heading_fragment_not_an_organisation"] > 0
    assert not any(o.subject.label.count(" / ") >= 2 for o in part.observations)
    assert not any(o.subject.label.startswith("Weitere Adressaten") for o in part.observations)


def test_no_invented_dates(results):
    for e in _consultations(results["fedlex_consultations"]):
        if "opened" not in e.node.attributes:
            assert e.validity.valid_from is None


def test_historic_multi_department_split(results):
    labels = {o.object.label for o in results["historic_consultations"].observations}
    assert not any(len(lbl.split("Eidgenössisches")) > 2 for lbl in labels)


@pytest.mark.parametrize("name", NAMES)
def test_idempotent(results, name):
    again = REGISTRY[name].run(HARVEST_DATA)
    first = results[name]
    assert {e.content_key() for e in again.entities} == {e.content_key() for e in first.entities}
    assert {o.content_key() for o in again.observations} == {o.content_key() for o in first.observations}
