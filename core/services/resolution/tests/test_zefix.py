from sl_ledger import InMemoryLedger
from sl_provenance import DocumentRef, EntityObservation, ExtractionMethod, ObservedNode
from sl_resolution import (
    UID_SCHEME,
    EntityResolver,
    InMemoryZefixIndex,
    ZefixRecord,
    resolve_org,
)
from sl_resolution.zefix import _format_uid
from sl_schema import NodeType


class TestFormatUid:
    def test_compact_uid_gets_canonical_punctuation(self) -> None:
        assert _format_uid("CHE107820275") == "CHE-107.820.275"

    def test_already_canonical_is_idempotent(self) -> None:
        assert _format_uid("CHE-107.820.275") == "CHE-107.820.275"

    def test_unexpected_value_untouched(self) -> None:
        assert _format_uid("not-a-uid") == "not-a-uid"

# A small offline index of real-shaped Swiss orgs (UIDs illustrative).
INDEX = InMemoryZefixIndex(
    [
        ZefixRecord(uid="CHE-105.962.823", name="economiesuisse", legal_form="Verein"),
        ZefixRecord(uid="CHE-101.123.456", name="Pro Natura", legal_form="Verein"),
        ZefixRecord(
            uid="CHE-105.000.111", name="Gruyère Energie SA", legal_form="Aktiengesellschaft"
        ),
        ZefixRecord(uid="CHE-100.222.333", name="Movendo", legal_form="Verein"),
    ]
)


class TestZefixResolution:
    def test_exact_match(self) -> None:
        m = resolve_org("economiesuisse", INDEX)
        assert m is not None
        assert m.record.uid == "CHE-105.962.823"

    def test_case_and_legal_form_variants_match(self) -> None:
        assert resolve_org("Economiesuisse", INDEX).record.uid == "CHE-105.962.823"
        assert resolve_org("Gruyère Energie", INDEX).record.uid == "CHE-105.000.111"

    def test_place_suffixed_name_matches(self) -> None:
        # normalization strips ", Bern" so this resolves to the registry record
        assert resolve_org("Movendo, Bern", INDEX).record.uid == "CHE-100.222.333"

    def test_unknown_org_returns_none(self) -> None:
        assert resolve_org("Verein für Beispielkultur", INDEX) is None

    def test_distinct_org_not_falsely_matched(self) -> None:
        # "Pro Natura" must not match economiesuisse despite both being Vereine
        m = resolve_org("Pro Natura Schweiz", INDEX)
        assert m is None or m.record.uid == "CHE-101.123.456"

    def test_prefix_similar_distinct_orgs_not_merged(self) -> None:
        # Regression: Jaro–Winkler scores these ~0.94 on the shared "Schweizerischer …verband"
        # skeleton, but they are different national associations. The token-overlap gate must
        # reject the match so we never anchor (and merge) distinct orgs to one UID.
        idx = InMemoryZefixIndex(
            [ZefixRecord(uid="CHE-103.089.103", name="Schweizerischer Feuerwehrverband")]
        )
        assert resolve_org("Schweizerischer Gewerbeverband", idx) is None


def _org_eo(name: str) -> EntityObservation:
    doc = DocumentRef.from_content(
        source_id="parliament_odata", uri="https://x", content=name.encode()
    )
    return EntityObservation(
        source_id="parliament_odata",
        document=doc,
        node=ObservedNode(type=NodeType.ORGANIZATION, label=name),
        extraction_method=ExtractionMethod.API_STRUCTURED,
        confidence=0.9,
    )


class TestResolverUidAnchoring:
    def test_org_clusters_get_uid_anchor(self) -> None:
        led = InMemoryLedger()
        led.append_entities(
            [
                _org_eo("economiesuisse"),
                _org_eo("Movendo, Bern"),
                _org_eo("Verein für Beispielkultur"),
            ]
        )
        result = EntityResolver(org_index=INDEX).resolve(led)
        orgs = {
            c.canonical_name.preferred(): c
            for c in result.clusters
            if c.type is NodeType.ORGANIZATION
        }
        assert orgs["economiesuisse"].anchor_scheme == UID_SCHEME
        assert orgs["economiesuisse"].anchor_id == "CHE-105.962.823"
        # place-suffixed name resolves to the registry record
        assert orgs["Movendo, Bern"].anchor_id == "CHE-100.222.333"
        # unknown org keeps no anchor (honest: not in registry index)
        assert orgs["Verein für Beispielkultur"].anchor_id is None

    def test_without_index_no_anchor(self) -> None:
        led = InMemoryLedger()
        led.append_entities([_org_eo("economiesuisse")])
        result = EntityResolver().resolve(led)  # no org_index
        org = next(c for c in result.clusters if c.type is NodeType.ORGANIZATION)
        assert org.anchor_id is None

    def test_cross_lingual_names_merge_via_uid(self) -> None:
        # #14: the same union declared in DE and FR resolves to one UID → one canonical org.
        index = InMemoryZefixIndex(
            [
                ZefixRecord(
                    uid="CHE-102.838.687",
                    name="Schweizerischer Gewerkschaftsbund",
                    aliases=("Union syndicale suisse", "Unione sindacale svizzera"),
                )
            ]
        )
        led = InMemoryLedger()
        led.append_entities(
            [_org_eo("Schweizerischer Gewerkschaftsbund"), _org_eo("Union syndicale suisse")]
        )
        result = EntityResolver(org_index=index).resolve(led)
        orgs = [c for c in result.clusters if c.type is NodeType.ORGANIZATION]
        assert len(orgs) == 1  # merged across languages
        assert orgs[0].anchor_id == "CHE-102.838.687"
        assert len(orgs[0].member_keys) == 2
