"""Stable canonical ids: unaffected by membership growth, redirectable on anchoring."""

from sl_ledger import InMemoryLedger
from sl_provenance import DocumentRef, EntityObservation, ExtractionMethod, ObservedNode
from sl_resolution import EntityResolver, InMemoryZefixIndex, ZefixRecord
from sl_resolution.stable_ids import anchor_key, id_class, id_for_key
from sl_schema import NodeType


def _eo(label: str, otype: NodeType = NodeType.ORGANIZATION, source: str = "s1"):
    return EntityObservation(
        source_id=source,
        document=DocumentRef.from_content(source_id=source, uri="x", content=label.encode()),
        node=ObservedNode(type=otype, label=label),
        extraction_method=ExtractionMethod.RULE_BASED,
        confidence=0.8,
    )


def _resolve(labels, **kw):
    led = InMemoryLedger()
    led.append_entities([_eo(lbl, t, s) for lbl, t, s in labels])
    return EntityResolver(**kw).resolve(led)


def _id_of(result, label, otype=NodeType.ORGANIZATION):
    from sl_resolution import mention_key

    return result.canonical_id(ObservedNode(type=otype, label=label))


def test_adding_a_larger_label_to_the_cluster_keeps_the_id() -> None:
    base = [("Muster Verband", NodeType.ORGANIZATION, "a"), ("Muster Verband AG", NodeType.ASSOCIATION, "b")]
    r1 = _resolve(base)
    cid = _id_of(r1, "Muster Verband")
    # a third source brings a label that sorts AFTER the existing smallest one
    r2 = _resolve([*base, ("Muster Verband Zusatz", NodeType.ORGANIZATION, "c")], body_match=True)
    assert _id_of(r2, "Muster Verband") == cid


def test_id_independent_of_source_set_and_order() -> None:
    a = _resolve([("Alpha Gruppe", NodeType.ORGANIZATION, "a"), ("Alpha Gruppe AG", NodeType.COMPANY, "b")])
    b = _resolve([("Alpha Gruppe AG", NodeType.COMPANY, "b"), ("Alpha Gruppe", NodeType.ORGANIZATION, "a")])
    assert _id_of(a, "Alpha Gruppe") == _id_of(b, "Alpha Gruppe") == id_for_key("org|name=alpha gruppe")


def test_type_revote_does_not_change_id() -> None:
    r1 = _resolve([("Beta Verein", NodeType.ORGANIZATION, "a")])
    r2 = _resolve([("Beta Verein", NodeType.ORGANIZATION, "a"), ("Beta Verein", NodeType.ASSOCIATION, "b")])
    assert _id_of(r1, "Beta Verein") == _id_of(r2, "Beta Verein")


def test_anchoring_changes_id_but_keeps_name_id_as_alt() -> None:
    labels = [("Gamma Handels AG", NodeType.COMPANY, "a")]
    before = _resolve(labels)
    index = InMemoryZefixIndex([ZefixRecord(uid="CHE-100.000.001", name="Gamma Handels AG")])
    after = _resolve(labels, org_index=index)
    (c,) = after.clusters
    assert c.anchor_id == "CHE-100.000.001"
    assert c.id == id_for_key(anchor_key(NodeType.COMPANY, "zefix/UID", "CHE-100.000.001"))
    assert before.clusters[0].id in c.alt_ids  # redirect from the pre-anchoring id


def test_anchored_id_ignores_label_changes() -> None:
    index = InMemoryZefixIndex([ZefixRecord(uid="CHE-100.000.002", name="Delta SA")])
    a = _resolve([("Delta SA", NodeType.COMPANY, "a")], org_index=index)
    b = _resolve([("Delta SA", NodeType.COMPANY, "a"), ("Delta S.A.", NodeType.COMPANY, "b")], org_index=index)
    assert a.clusters[0].id == b.clusters[0].id


def test_homonym_clusters_get_distinct_ids() -> None:
    led = InMemoryLedger()
    led.append_entities([_eo("Epsilon", NodeType.PERSON), _eo("Epsilon", NodeType.ORGANIZATION)])
    ids = {c.id for c in EntityResolver().resolve(led).clusters}
    assert len(ids) == 2
    assert id_class(NodeType.PERSON) != id_class(NodeType.ORGANIZATION)
