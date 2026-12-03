"""Extraction-method taxonomy and the principled confidence prior.

Confidence is never a magic number: every observation's prior is a deterministic function of
(source tier, extraction method). Pipelines may *lower* confidence for specific reasons but
should start from this shared baseline so scores are comparable across sources.
"""

from __future__ import annotations

from enum import StrEnum

from sl_schema import Confidence

from sl_provenance.sources import Source, SourceTier


class ExtractionMethod(StrEnum):
    """How a fact was obtained, ordered roughly by trustworthiness."""

    API_STRUCTURED = "api_structured"  # parsed from a structured API response
    RULE_BASED = "rule_based"  # deterministic parser over semi-structured data
    OCR = "ocr"  # optical character recognition
    LLM_ASSISTED = "llm_assisted"  # LLM extraction (must be source-verifiable)
    MANUAL_VERIFIED = "manual_verified"  # a human checked and confirmed
    DERIVED = "derived"  # produced by an inference rule, not read from a source


# Trust multiplier per source tier.
_TIER_FACTOR: dict[SourceTier, float] = {
    SourceTier.PRIMARY_OFFICIAL: 1.00,
    SourceTier.OFFICIAL_GAZETTE: 0.92,
    SourceTier.CURATED_SECONDARY: 0.88,
    SourceTier.AGGREGATOR: 0.80,
}

# Ceiling per extraction method (the most a fact obtained this way can be trusted).
_METHOD_CEILING: dict[ExtractionMethod, float] = {
    ExtractionMethod.MANUAL_VERIFIED: 0.99,
    ExtractionMethod.API_STRUCTURED: 0.98,
    ExtractionMethod.RULE_BASED: 0.93,
    ExtractionMethod.OCR: 0.80,
    ExtractionMethod.LLM_ASSISTED: 0.75,
    ExtractionMethod.DERIVED: 0.70,
}


def base_confidence(source: Source, method: ExtractionMethod) -> Confidence:
    """Deterministic confidence prior for a freshly extracted observation.

    The method ceiling is scaled by the source tier, so e.g. a structured pull from the
    Parliament API scores higher than the same method from an aggregator mirror.
    """
    value = _METHOD_CEILING[method] * _TIER_FACTOR[source.tier]
    # Clamp into [0, 1] for safety; round to keep scores stable/reproducible.
    return round(min(1.0, max(0.0, value)), 4)
