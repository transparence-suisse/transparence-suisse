import gzip
import json

from sl_schema import NodeType, Predicate, validate_edge_types

from st_adapters.base import REGISTRY
from st_adapters.cli import load_all

load_all()

NATURAL = "nicht als juristische Person erkennbar"


def _award(i, supplier_name, kind="organisation", value=100000):
    return {
        "id": f"pub{i}", "project_id": f"proj{i}", "notice_number": f"{i}-01", "url": f"https://www.simap.ch/de/project-detail/proj{i}",
        "procedure": "direct", "cpv": "71240000", "published": "2026-05-02", "award_date": "2026-04-30",
        "authority": "Gemeinde Köniz", "canton": "BE", "level": "communal", "legal_ground": "Art. 21 Abs. 2 Bst. i IVöB",
        "suppliers": [{"name": supplier_name, "kind": kind, "canton": "ZH" if supplier_name else None, "value_chf": value}],
    }


def _data(tmp_path, awards):
    d = tmp_path / "data"
    d.mkdir()
    (d / "simap_awards.json.gz").write_bytes(gzip.compress(json.dumps({"awards": awards}).encode("utf-8")))
    return d


def test_registered():
    assert "simap" in REGISTRY


def test_pattern_matches_procurement_adapter(tmp_path):
    res = REGISTRY["simap"].run(_data(tmp_path, [_award(1, "Muster Planer AG")]))
    for o in res.observations:
        validate_edge_types(o.predicate, o.subject.type, o.object.type)
    rc = [o for o in res.observations if o.predicate is Predicate.RECEIVED_CONTRACT]
    ab = [o for o in res.observations if o.predicate is Predicate.AWARDED_BY]
    assert len(rc) == len(ab) == 1
    assert ab[0].object.type is NodeType.AGENCY
    assert ab[0].object.attributes["canton"] == "BE" and ab[0].object.attributes["level"] == "communal"
    assert ab[0].subject.attributes["amount_chf"] == "100000"
    assert rc[0].validity.valid_from.isoformat() == "2026-04-30"


def test_natural_person_supplier_is_never_a_node(tmp_path):
    res = REGISTRY["simap"].run(_data(tmp_path, [_award(2, None, kind=NATURAL)]))
    labels = [e.node.label for e in res.entities]
    assert [e.node.type for e in res.entities if e.node.type is not NodeType.PROCUREMENT_CONTRACT] == [NodeType.AGENCY]
    assert not any(o.predicate is Predicate.RECEIVED_CONTRACT for o in res.observations)
    assert any(o.predicate is Predicate.AWARDED_BY for o in res.observations)
    assert res.skipped["supplier_not_named_not_identifiable_as_legal_person"] == 1
    assert len(labels) == 2


def test_skips_counted_and_idempotent(tmp_path):
    bad = {**_award(3, "X AG"), "authority": ""}
    nosup = {**_award(4, "Y AG"), "suppliers": []}
    d = _data(tmp_path, [bad, nosup, _award(5, "Z AG")])
    a, b = REGISTRY["simap"].run(d), REGISTRY["simap"].run(d)
    assert a.skipped["no_authority"] == 1 and a.skipped["no_supplier_in_notice"] == 1
    assert [e.content_key() for e in a.entities] == [e.content_key() for e in b.entities]


def test_archive_file_is_read_when_present_and_detail_less_notices_are_skipped(tmp_path):
    d = _data(tmp_path, [_award(6, "Muster Planer AG")])
    arch = {**_award(7, "Alt AG"), "id": "1321997", "project_id": 253817, "detail": True}
    listed = {**_award(8, None), "id": "1321998", "project_id": 253818, "detail": False, "suppliers": []}
    (d / "simap_awards_archive.json.gz").write_bytes(gzip.compress(json.dumps({"awards": [arch, listed]}).encode("utf-8")))
    res = REGISTRY["simap"].run(d)
    urls = {e.node.attributes.get("notice_url") for e in res.entities if e.node.type is NodeType.PROCUREMENT_CONTRACT}
    assert "https://archive.simap.ch/detail/1321997" in urls
    assert "https://www.simap.ch/de/project-detail/proj6" in urls
    assert res.skipped["no_supplier_in_notice"] == 1
    assert "simap_awards_archive.json.gz" not in REGISTRY["simap"].inputs


def test_authority_drops_representative_firm():
    from st_adapters.sources.simap import authority_name
    assert authority_name("Gemeinde Wohlen (Publis Public Info Service AG)") == "Gemeinde Wohlen"
    assert authority_name("Fondation de l'Orme (AMO: Fischer Montavon+ associés SA) ") == "Fondation de l'Orme"
    assert authority_name("Zürcher Hochschule der Künste ZHdK (Drees & Sommer Schweiz AG)") == \
        "Zürcher Hochschule der Künste ZHdK"
    # a parenthetical that is not a firm stays
    assert authority_name("Etat de Genève - Direction des projets d'espaces publics (DPEP)") == \
        "Etat de Genève - Direction des projets d'espaces publics (DPEP)"
