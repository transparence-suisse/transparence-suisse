"""Canonical Tier-2 models: the resolved entities and reconciled edges that populate Neo4j.

Every canonical object carries its provenance as back-references (``observation_ids``) into
the immutable Tier-1 ledger, plus a confidence and an ``observed``/``inferred`` mode. An edge
with no supporting observations is rejected at construction — no fact without evidence.
"""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from sl_schema.values import Bitemporal, Confidence, LangString
from sl_schema.vocab import NodeType, Predicate


class RelationshipMode(StrEnum):
    """Whether an edge is directly attested by a source or derived by an inference rule.
    Inferred edges must always name their ``inference_method`` and are surfaced distinctly
    in the UI (ADR 0002)."""

    OBSERVED = "observed"
    INFERRED = "inferred"


class CanonicalEntity(BaseModel):
    """A resolved real-world entity (the merge target of one or more source identities)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    type: NodeType
    # A PERSON who holds a political mandate also gets the POLITICIAN label, etc.
    extra_labels: frozenset[NodeType] = frozenset()
    canonical_name: LangString
    aliases: tuple[str, ...] = ()
    # Deterministic anchor identifier when one exists (UID for companies,
    # PersonNumber for parliamentarians). Drives high-confidence resolution.
    anchor_scheme: str | None = None
    anchor_id: str | None = None
    attributes: dict[str, str] = Field(default_factory=dict)
    confidence: Confidence = 1.0
    observation_ids: tuple[UUID, ...] = ()

    @model_validator(mode="after")
    def _check(self) -> CanonicalEntity:
        if self.type in self.extra_labels:
            raise ValueError("primary type must not be repeated in extra_labels")
        if (self.anchor_scheme is None) != (self.anchor_id is None):
            raise ValueError("anchor_scheme and anchor_id must be set together or both omitted")
        return self

    @property
    def labels(self) -> frozenset[NodeType]:
        """All Neo4j labels for this node: the primary type plus any extra labels."""
        return frozenset({self.type, *self.extra_labels})


class CanonicalEdge(BaseModel):
    """A reconciled relationship between two canonical entities."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    predicate: Predicate
    subject_id: UUID
    object_id: UUID
    temporal: Bitemporal = Field(default_factory=Bitemporal)
    confidence: Confidence
    mode: RelationshipMode = RelationshipMode.OBSERVED
    # Required when mode is INFERRED; names the rule that produced the edge.
    inference_method: str | None = None
    # Back-references into the Tier-1 ledger. Must be non-empty for OBSERVED edges.
    observation_ids: tuple[UUID, ...] = ()
    attributes: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self) -> CanonicalEdge:
        if self.subject_id == self.object_id:
            raise ValueError("self-loops are not permitted")
        if self.mode is RelationshipMode.OBSERVED and not self.observation_ids:
            raise ValueError("observed edge requires at least one supporting observation")
        if self.mode is RelationshipMode.INFERRED and not self.inference_method:
            raise ValueError("inferred edge requires an inference_method")
        return self
