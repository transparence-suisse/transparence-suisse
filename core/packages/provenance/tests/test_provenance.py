from uuid import uuid4

import pytest
from pydantic import ValidationError
from sl_provenance import (
    DocumentRef,
    ExtractionMethod,
    Observation,
    ObservedNode,
    ProvenanceChain,
    ProvenanceStep,
    SourceTier,
    StepKind,
    base_confidence,
    get_source,
    sha256_hex,
)
from sl_schema import NodeType, Predicate, RelationshipMode, ValidityPeriod


class TestSourceRegistry:
    def test_known_sources_present(self) -> None:
        for sid in ("parliament_odata", "zefix_rest", "sogc", "lobbywatch", "simap"):
            assert get_source(sid).id == sid

    def test_unknown_source_raises(self) -> None:
        with pytest.raises(KeyError):
            get_source("nope")


class TestConfidencePrior:
    def test_official_api_beats_aggregator_llm(self) -> None:
        official = base_confidence(get_source("parliament_odata"), ExtractionMethod.API_STRUCTURED)
        aggregated = base_confidence(get_source("opendata_swiss"), ExtractionMethod.LLM_ASSISTED)
        assert official > aggregated

    def test_within_unit_interval(self) -> None:
        for sid in ("parliament_odata", "sogc", "lobbywatch"):
            for method in ExtractionMethod:
                c = base_confidence(get_source(sid), method)
                assert 0.0 <= c <= 1.0

    def test_curated_tier_factor_applies(self) -> None:
        # Manual verification from a curated source is high but below official ceiling.
        c = base_confidence(get_source("lobbywatch"), ExtractionMethod.MANUAL_VERIFIED)
        assert 0.8 < c < 0.99


class TestDocumentRef:
    def test_hash_roundtrip(self) -> None:
        content = b'{"value": 1}'
        ref = DocumentRef.from_content(source_id="zefix_rest", uri="https://x", content=content)
        assert ref.content_sha256 == sha256_hex(content)
        assert ref.matches(content)
        assert not ref.matches(b"tampered")


class TestObservedNode:
    def test_key_must_pair(self) -> None:
        with pytest.raises(ValidationError):
            ObservedNode(type=NodeType.PERSON, label="X", source_key="123")

    def test_valid_anchored_node(self) -> None:
        node = ObservedNode(
            type=NodeType.PERSON,
            label="Hans Muster",
            source_key="123",
            source_key_scheme="parliament/PersonNumber",
        )
        assert node.source_key == "123"


def _doc(source_id: str = "parliament_odata") -> DocumentRef:
    return DocumentRef.from_content(source_id=source_id, uri="https://x", content=b"x")


class TestObservation:
    def test_document_source_must_match(self) -> None:
        with pytest.raises(ValidationError):
            Observation(
                source_id="zefix_rest",
                document=_doc("parliament_odata"),
                predicate=Predicate.MEMBER_OF,
                subject=ObservedNode(type=NodeType.PERSON, label="A"),
                object=ObservedNode(type=NodeType.PARTY, label="B"),
                extraction_method=ExtractionMethod.API_STRUCTURED,
                confidence=0.9,
            )

    def test_derived_method_cannot_be_observed(self) -> None:
        with pytest.raises(ValidationError):
            Observation(
                source_id="parliament_odata",
                document=_doc(),
                predicate=Predicate.ASSOCIATED_WITH,
                subject=ObservedNode(type=NodeType.PERSON, label="A"),
                object=ObservedNode(type=NodeType.COMPANY, label="B"),
                extraction_method=ExtractionMethod.DERIVED,
                mode=RelationshipMode.OBSERVED,
                confidence=0.5,
            )

    def test_valid_observation(self) -> None:
        obs = Observation(
            source_id="parliament_odata",
            document=_doc(),
            predicate=Predicate.SITS_ON_COMMITTEE,
            subject=ObservedNode(
                type=NodeType.PERSON,
                label="Hans Muster",
                source_key="123",
                source_key_scheme="parliament/PersonNumber",
            ),
            object=ObservedNode(type=NodeType.COMMITTEE, label="WAK-N"),
            validity=ValidityPeriod(),
            extraction_method=ExtractionMethod.API_STRUCTURED,
            confidence=base_confidence(
                get_source("parliament_odata"), ExtractionMethod.API_STRUCTURED
            ),
        )
        assert obs.confidence > 0.9
        assert obs.source_id == "parliament_odata"


class TestProvenanceChain:
    def test_extend_is_immutable_and_tracks_inference(self) -> None:
        chain = ProvenanceChain()
        step = ProvenanceStep(
            kind=StepKind.RECONCILIATION,
            actor="services.reconciliation",
            version="0.1.0",
            params_hash="abc",
            input_ids=(uuid4(),),
        )
        extended = chain.extend(step)
        assert len(chain.steps) == 0  # original unchanged
        assert len(extended.steps) == 1
        assert extended.is_observed_only

    def test_inference_step_flips_observed_only(self) -> None:
        chain = ProvenanceChain().extend(
            ProvenanceStep(
                kind=StepKind.INFERENCE,
                actor="services.analytics",
                version="0.1.0",
                params_hash="x",
            )
        )
        assert not chain.is_observed_only

    def test_tier_enum_ordering_exists(self) -> None:
        assert SourceTier.PRIMARY_OFFICIAL != SourceTier.AGGREGATOR
