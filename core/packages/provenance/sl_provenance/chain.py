"""Provenance chain — the lineage of processing steps behind any canonical fact.

Where ``Observation`` answers "which source said this", the chain answers "what did we *do*
to turn raw observations into this canonical edge". Each step pins the component **version**
and a hash of its parameters, so a result can be tied to the exact code+config that produced
it. This is what makes Tier 2 reproducible (ADR 0001).
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StepKind(StrEnum):
    INGESTION = "ingestion"
    RESOLUTION = "resolution"
    RECONCILIATION = "reconciliation"
    INFERENCE = "inference"


class ProvenanceStep(BaseModel):
    """One processing step in the lineage."""

    model_config = ConfigDict(frozen=True)

    kind: StepKind
    actor: str  # component name, e.g. "services.reconciliation"
    version: str  # pinned version/commit of that component
    params_hash: str  # hash of the config/parameters used
    input_ids: tuple[UUID, ...] = ()  # observation/entity ids consumed
    at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    note: str = ""


class ProvenanceChain(BaseModel):
    """Ordered lineage from raw observations to a canonical element."""

    model_config = ConfigDict(frozen=True)

    steps: tuple[ProvenanceStep, ...] = ()

    def extend(self, step: ProvenanceStep) -> ProvenanceChain:
        """Return a new chain with ``step`` appended (chains are immutable)."""
        return ProvenanceChain(steps=(*self.steps, step))

    @property
    def is_observed_only(self) -> bool:
        """True if no inference step was involved — i.e. the result is directly attested."""
        return all(s.kind is not StepKind.INFERENCE for s in self.steps)
