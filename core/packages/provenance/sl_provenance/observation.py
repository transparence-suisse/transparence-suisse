"""The Observation — the atomic, immutable Tier-1 record.

An observation says: *source S, in document D, asserts that this raw subject stands in this
predicate to this raw object, valid over this period, extracted by method M, at confidence C.*

Observations are never mutated. A correction is a new observation; a retraction is a new
observation flagged ``retracts``. Entity resolution later attaches canonical IDs to the raw
``ObservedNode`` endpoints — but the raw values are preserved forever for audit.
"""

from __future__ import annotations

import hashlib
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sl_schema import Confidence, Lang, NodeType, Predicate, RelationshipMode, ValidityPeriod

from sl_provenance.document import DocumentRef
from sl_provenance.methods import ExtractionMethod


class ObservedNode(BaseModel):
    """An entity *as it appeared in a source* — not yet resolved to a canonical entity.

    ``source_key`` is the resolution gold: when a source exposes a stable local identifier
    (Parliament ``PersonNumber``, Zefix ``UID``), deterministic anchoring becomes possible.
    When it doesn't (a free-text name in a gazette), only ``label`` is available and the
    probabilistic resolver takes over.
    """

    model_config = ConfigDict(frozen=True)

    type: NodeType
    label: str  # raw name/text exactly as it appeared
    lang: Lang | None = None
    source_key: str | None = None  # source-local stable id, if any
    source_key_scheme: str | None = None  # e.g. "parliament/PersonNumber", "zefix/UID"
    attributes: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_key(self) -> ObservedNode:
        if (self.source_key is None) != (self.source_key_scheme is None):
            raise ValueError("source_key and source_key_scheme must be set together")
        return self


class Observation(BaseModel):
    """An immutable assertion from a single source. The unit of the Tier-1 ledger."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    source_id: str
    document: DocumentRef
    predicate: Predicate
    subject: ObservedNode
    object: ObservedNode
    validity: ValidityPeriod = Field(default_factory=ValidityPeriod)
    extraction_method: ExtractionMethod
    confidence: Confidence
    mode: RelationshipMode = RelationshipMode.OBSERVED
    # Raw payload fragment that justifies this observation (for audit/debug).
    raw: dict[str, str] = Field(default_factory=dict)
    attributes: dict[str, str] = Field(default_factory=dict)
    # If this observation supersedes/retracts an earlier one (e.g. a resignation).
    retracts: UUID | None = None

    @model_validator(mode="after")
    def _check(self) -> Observation:
        if self.document.source_id != self.source_id:
            raise ValueError("document.source_id must equal observation.source_id")
        if self.mode is RelationshipMode.OBSERVED and (
            self.extraction_method is ExtractionMethod.DERIVED
        ):
            raise ValueError("DERIVED extraction implies an inferred observation, not observed")
        return self

    def _node_key(self, node: ObservedNode) -> str:
        if node.source_key_scheme and node.source_key:
            return f"{node.source_key_scheme}={node.source_key}"
        return f"{node.type}:{node.label.strip().casefold()}"

    def content_key(self) -> str:
        """Deterministic identity of the *fact* (ignoring this row's UUID / recorded_at).

        Re-ingesting the same fact from the same source document yields the same key, so the
        ledger can dedup and ingestion stays incremental/idempotent. Two genuinely different
        validity periods, predicates, or endpoints produce different keys.
        """
        parts = (
            self.source_id,
            self.document.source_record_id or self.document.uri,
            self.predicate.value,
            self._node_key(self.subject),
            self._node_key(self.object),
            str(self.validity.valid_from or ""),
            str(self.validity.valid_to or ""),
        )
        return hashlib.sha256("␟".join(parts).encode()).hexdigest()


def _node_identity(node: ObservedNode) -> str:
    if node.source_key_scheme and node.source_key:
        return f"{node.source_key_scheme}={node.source_key}"
    return f"{node.type}:{node.label.strip().casefold()}"


class EntityObservation(BaseModel):
    """An immutable assertion that an *entity* exists with these attributes, per one source.

    Where ``Observation`` records relationships (edges), this records nodes — a parliamentarian's
    name and council, a committee's title, a company's UID and legal form. Reconciliation merges
    these into canonical entities; the raw attributes are preserved for audit.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    source_id: str
    document: DocumentRef
    node: ObservedNode
    validity: ValidityPeriod = Field(default_factory=ValidityPeriod)
    extraction_method: ExtractionMethod
    confidence: Confidence

    @model_validator(mode="after")
    def _check(self) -> EntityObservation:
        if self.document.source_id != self.source_id:
            raise ValueError("document.source_id must equal observation.source_id")
        return self

    def content_key(self) -> str:
        attrs = ";".join(f"{k}={v}" for k, v in sorted(self.node.attributes.items()))
        parts = (
            self.source_id,
            self.document.source_record_id or self.document.uri,
            _node_identity(self.node),
            attrs,
            str(self.validity.valid_from or ""),
            str(self.validity.valid_to or ""),
        )
        return hashlib.sha256("␟".join(parts).encode()).hexdigest()
