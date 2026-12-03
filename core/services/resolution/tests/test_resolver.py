from collections import Counter
from pathlib import Path

from sl_ingestion.parliament import ingest_from_fixtures
from sl_ledger import InMemoryLedger
from sl_provenance import DocumentRef, EntityObservation, ExtractionMethod, ObservedNode
from sl_resolution import ConfidenceBands, EntityResolver
from sl_schema import ORG_TYPES, NodeType

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "parliament"


def _parliament_ledger() -> InMemoryLedger:
    led = InMemoryLedger()
    ingest_from_fixtures(led, FIXTURES)
    return led


def _person_eo(
    label: str, *, birth: str | None = None, canton: str | None = None, source: str = "sogc"
) -> EntityObservation:
    attrs: dict[str, str] = {}
    if birth:
        attrs["date_of_birth"] = birth
    if canton:
        attrs["canton"] = canton
    doc = DocumentRef.from_content(source_id=source, uri="https://x", content=label.encode())
    return EntityObservation(
        source_id=source,
        document=doc,
        node=ObservedNode(type=NodeType.PERSON, label=label, attributes=attrs),
        extraction_method=ExtractionMethod.RULE_BASED,
        confidence=0.8,
    )


def _org_eo(label: str, otype: NodeType, source: str = "register") -> EntityObservation:
    doc = DocumentRef.from_content(source_id=source, uri="https://x", content=label.encode())
    return EntityObservation(
        source_id=source,
        document=doc,
        node=ObservedNode(type=otype, label=label),
        extraction_method=ExtractionMethod.RULE_BASED,
        confidence=0.8,
    )


class TestAnchoredResolution:
    def test_cluster_counts_by_type(self) -> None:
        result = EntityResolver().resolve(_parliament_ledger())
        counts = Counter(c.type for c in result.clusters)
        assert counts[NodeType.PERSON] == 3
        assert counts[NodeType.COMMITTEE] == 2
        assert counts[NodeType.ORGANIZATION] == 3
        assert counts[NodeType.PARTY] == 2
        assert counts[NodeType.COUNCIL] == 2
        assert counts[NodeType.PARLIAMENTARY_GROUP] == 2

    def test_persons_anchored_with_confidence_one(self) -> None:
        result = EntityResolver().resolve(_parliament_ledger())
        persons = [c for c in result.clusters if c.type is NodeType.PERSON]
        assert all(c.anchor_scheme == "parliament/PersonNumber" for c in persons)
        assert all(c.confidence == 1.0 for c in persons)

    def test_canonical_id_resolves_observed_node(self) -> None:
        ledger = _parliament_ledger()
        result = EntityResolver().resolve(ledger)
        # take any person subject from the ledger and resolve it
        obs = next(o for o in ledger.iter_all())
        cid = result.canonical_id(obs.subject)
        assert cid is not None
        assert result.cluster(cid) is not None


class TestReproducibility:
    def test_cluster_ids_are_stable_across_runs(self) -> None:
        ledger = _parliament_ledger()
        ids1 = {c.id for c in EntityResolver().resolve(ledger).clusters}
        ids2 = {c.id for c in EntityResolver().resolve(ledger).clusters}
        assert ids1 == ids2


class TestProbabilisticLinking:
    def test_spelling_variant_with_corroboration_merges(self) -> None:
        led = InMemoryLedger()
        led.append_entity(_person_eo("Hans Müller", birth="1965-04-01", canton="Zürich"))
        led.append_entity(_person_eo("Hans Mueller", birth="1965-04-01", canton="Zürich"))
        result = EntityResolver().resolve(led)
        persons = [c for c in result.clusters if c.type is NodeType.PERSON]
        assert len(persons) == 1  # merged into one canonical person
        assert len(persons[0].member_keys) == 2

    def test_borderline_pair_goes_to_review_not_merge(self) -> None:
        # Unreachable auto-merge threshold forces any positive match into the review queue.
        bands = ConfidenceBands(auto_merge=0.99999, review_low=0.0001)
        led = InMemoryLedger()
        led.append_entity(_person_eo("Hans Müller"))
        led.append_entity(_person_eo("Hans Mueller"))
        result = EntityResolver(bands=bands).resolve(led)
        persons = [c for c in result.clusters if c.type is NodeType.PERSON]
        assert len(persons) == 2  # NOT merged
        assert len(result.review_queue) >= 1
        assert result.review_queue[0].reason  # human-readable explanation present

    def test_distinct_people_stay_separate(self) -> None:
        led = InMemoryLedger()
        led.append_entity(_person_eo("Hans Muster", birth="1965"))
        led.append_entity(_person_eo("Maria Beispiel", birth="1980"))
        result = EntityResolver().resolve(led)
        assert len([c for c in result.clusters if c.type is NodeType.PERSON]) == 2


class TestOrgUnification:
    def test_same_org_under_different_types_merges(self) -> None:
        # The register tags one org as the generic ORGANIZATION and elsewhere as ASSOCIATION;
        # by-type grouping used to keep them apart. They must collapse to ONE specific node.
        led = InMemoryLedger()
        led.append_entity(_org_eo("GastroSuisse", NodeType.ORGANIZATION))
        led.append_entity(_org_eo("GastroSuisse, Zürich", NodeType.ASSOCIATION))
        orgs = [c for c in EntityResolver().resolve(led).clusters if c.type in ORG_TYPES]
        assert len(orgs) == 1
        assert orgs[0].type is NodeType.ASSOCIATION  # specific beats generic ORGANIZATION
        assert len(orgs[0].member_keys) == 2  # both source mentions retained

    def test_parenthetical_and_place_variants_merge(self) -> None:
        led = InMemoryLedger()
        led.append_entity(
            _org_eo("Schweizerischer Gewerbeverband (sgv), Bern", NodeType.ASSOCIATION)
        )
        led.append_entity(_org_eo("Schweizerischer Gewerbeverband", NodeType.ASSOCIATION))
        orgs = [c for c in EntityResolver().resolve(led).clusters if c.type in ORG_TYPES]
        assert len(orgs) == 1

    def test_distinct_orgs_stay_separate(self) -> None:
        # Guard against over-merging: municipal vs trade association differ by one stem.
        led = InMemoryLedger()
        led.append_entity(_org_eo("Schweizerischer Gemeindeverband", NodeType.ASSOCIATION))
        led.append_entity(_org_eo("Schweizerischer Gewerbeverband", NodeType.ASSOCIATION))
        orgs = [c for c in EntityResolver().resolve(led).clusters if c.type in ORG_TYPES]
        assert len(orgs) == 2


def _tier_of(pairs, *, body_match=True):
    """pairs: [(label, source_id)] -> the tier of the single cross-source cluster (or "" )."""
    led = InMemoryLedger()
    for label, src in pairs:
        led.append_entity(_org_eo(label, NodeType.COMPANY, source=src))
    res = EntityResolver(body_match=body_match).resolve(led)
    cross = [c for c in res.clusters if len(c.source_ids) >= 2]
    assert len(cross) <= 1
    return cross[0].link_tier if cross else None


class TestLinkTiers:
    def test_identical_name_compatible_form_is_exact(self) -> None:
        assert _tier_of([("Muster AG", "a"), ("Muster SA", "b")]) == "exact"

    def test_containment_match_is_fuzzy(self) -> None:
        t = _tier_of([("Schweizerischer Bauernverband", "a"), ("Schweizer Bauernverband (SBV)", "b")])
        assert t == "fuzzy"

    def test_audit_false_merges_do_not_link(self) -> None:
        assert _tier_of([("Rahn AG", "a"), ("Rahn-Stiftung", "b")]) is None
        assert _tier_of([("H. Theiler GmbH", "a"), ("Theiler Landschaft GmbH", "b")]) is None

    def test_single_source_has_no_tier(self) -> None:
        led = InMemoryLedger()
        led.append_entity(_org_eo("Muster AG", NodeType.COMPANY, source="a"))
        led.append_entity(_org_eo("Muster SA", NodeType.COMPANY, source="a"))
        assert all(c.link_tier == "" for c in EntityResolver().resolve(led).clusters)

    def test_anchor_not_carried_by_all_members_is_not_anchored(self) -> None:
        # UID oracle case: a cluster anchored on one source key had merged a second,
        # differently keyed body by name (Verband vs. its Sterbekasse).
        import dataclasses

        from sl_resolution.resolver import Mention, link_tier

        led = InMemoryLedger()
        led.append_entity(_org_eo("Verband Kantonspolizei Thurgau", NodeType.ASSOCIATION, "a"))
        base = EntityResolver().resolve(led).clusters[0]
        cluster = dataclasses.replace(base, anchor_scheme="lw", anchor_id="1")
        m1 = Mention(key="k1", type=NodeType.ASSOCIATION, anchor=("lw", "1"), source_ids={"a", "b"})
        m2 = Mention(key="k2", type=NodeType.ASSOCIATION, anchor=("lw", "2"), source_ids={"a", "b"})
        m3 = Mention(key="k3", type=NodeType.ASSOCIATION, anchor=None, source_ids={"a"})
        assert link_tier(cluster, [m1]) == "anchored"
        assert link_tier(cluster, [m1, m2]) != "anchored"
        assert link_tier(cluster, [m1, m3]) != "anchored"

    def test_zefix_uid_cluster_is_anchored(self) -> None:
        from sl_resolution import InMemoryZefixIndex, ZefixRecord

        led = InMemoryLedger()
        led.append_entity(_org_eo("Muster Holding AG", NodeType.COMPANY, source="a"))
        led.append_entity(_org_eo("Muster Holding SA", NodeType.COMPANY, source="b"))
        idx = InMemoryZefixIndex([ZefixRecord(uid="CHE-1.2.3", name="Muster Holding AG")])
        res = EntityResolver(org_index=idx).resolve(led)
        assert [c.link_tier for c in res.clusters if len(c.source_ids) >= 2] == ["anchored"]


def test_similar_uid_match_is_not_anchored() -> None:
    from sl_resolution import InMemoryZefixIndex, ZefixRecord

    led = InMemoryLedger()
    led.append_entity(_org_eo("Muster Holding AG", NodeType.COMPANY, source="a"))
    led.append_entity(_org_eo("Muster Holding AG.", NodeType.COMPANY, source="b"))
    led.append_entity(_org_eo("Muster Holding Zug AG", NodeType.COMPANY, source="b"))
    idx = InMemoryZefixIndex([ZefixRecord(uid="CHE-1.2.3", name="Muster Holding AG")])
    res = EntityResolver(org_index=idx).resolve(led)
    uid = [c for c in res.clusters if c.anchor_id == "CHE-1.2.3"]
    assert uid and all(c.link_tier != "anchored" for c in uid if c.attributes.get("uid_link") != "exact")
    assert any(c.attributes.get("uid_link") == "similar" for c in uid)
