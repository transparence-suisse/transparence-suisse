"""Build the canonical graph (Tier 2) from the ledger (Tier 1) + resolution clusters.

Pure, deterministic transformation:
  - one ``CanonicalEntity`` per resolution cluster,
  - one ``CanonicalEdge`` per distinct (subject, predicate, object, validity), reconciling all
    supporting observations (confidence combined by noisy-OR — more independent sources ⇒ higher
    confidence), back-referencing every supporting observation id.

Invalid edges (failing the schema's domain/range) are dropped and reported, never written — a
reliability guard against malformed extractions. IDs are uuid5-derived so the same inputs always
produce the same graph (ADR 0001).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from sl_ledger import ObservationLedger
from sl_resolution import EntityCluster, ResolutionResult, mention_key
from sl_schema import (
    Bitemporal,
    CanonicalEdge,
    CanonicalEntity,
    NodeType,
    Predicate,
    RelationshipMode,
    ValidityPeriod,
    edge_is_allowed,
)

_EDGE_NS = uuid.UUID("5b6f7d2e-0000-4000-8000-ed9e00000001")


def noisy_or(confidences: list[float]) -> float:
    """Combine independent confidences: corroboration raises certainty. 1 - Π(1 - c)."""
    product = 1.0
    for c in confidences:
        product *= 1.0 - c
    return round(1.0 - product, 6)


def _validity_key(v: ValidityPeriod) -> str:
    return f"{v.valid_from or ''}..{v.valid_to or ''}"


@dataclass
class BuildReport:
    entities: int = 0
    edges: int = 0
    dropped_invalid: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)


def _supporting_observations(
    ledger: ObservationLedger,
) -> dict[str, set[UUID]]:
    """Map each mention key → the set of observation ids (entity + relationship) about it."""
    support: dict[str, set[UUID]] = defaultdict(set)
    for eo in ledger.iter_entities():
        support[mention_key(eo.node)].add(eo.id)
    for obs in ledger.iter_all():
        support[mention_key(obs.subject)].add(obs.id)
        support[mention_key(obs.object)].add(obs.id)
    return support


def build_entities(
    clusters: list[EntityCluster], support: dict[str, set[UUID]]
) -> dict[UUID, CanonicalEntity]:
    out: dict[UUID, CanonicalEntity] = {}
    for c in clusters:
        obs_ids: set[UUID] = set()
        for mk in c.member_keys:
            obs_ids |= support.get(mk, set())
        out[c.id] = CanonicalEntity(
            id=c.id,
            type=c.type,
            canonical_name=c.canonical_name,
            aliases=c.aliases,
            anchor_scheme=c.anchor_scheme,
            anchor_id=c.anchor_id,
            attributes={k: str(v) for k, v in c.attributes.items()},
            confidence=c.confidence,
            observation_ids=tuple(sorted(obs_ids, key=str)),
        )
    return out


@dataclass
class _EdgeAccumulator:
    predicate: Predicate
    subject_id: UUID
    object_id: UUID
    validity: ValidityPeriod
    confidences: list[float] = field(default_factory=list)
    observation_ids: set[UUID] = field(default_factory=set)
    sources: set[str] = field(default_factory=set)
    latest_recorded: datetime | None = None
    attributes: dict[str, str] = field(default_factory=dict)


def build_edges(
    ledger: ObservationLedger,
    resolution: ResolutionResult,
    entities: dict[UUID, CanonicalEntity],
    report: BuildReport,
) -> list[CanonicalEdge]:
    acc: dict[tuple[str, str, str, str], _EdgeAccumulator] = {}

    for obs in ledger.iter_all():
        subj_id = resolution.canonical_id(obs.subject)
        obj_id = resolution.canonical_id(obs.object)
        if subj_id is None or obj_id is None:
            report.dropped_invalid.append(f"unresolved endpoint for {obs.predicate} ({obs.id})")
            continue
        subj_type = entities[subj_id].type
        obj_type = entities[obj_id].type
        if not edge_is_allowed(obs.predicate, subj_type, obj_type):
            report.dropped_invalid.append(
                f"{subj_type} -[{obs.predicate}]-> {obj_type} (obs {obs.id})"
            )
            continue
        # All observations of the same (subject, predicate, object, validity) collapse to one
        # canonical edge; the key is what defines "the same fact" for reconciliation.
        key = (obs.predicate.value, str(subj_id), str(obj_id), _validity_key(obs.validity))
        a = acc.get(key)
        if a is None:
            a = _EdgeAccumulator(obs.predicate, subj_id, obj_id, obs.validity)
            acc[key] = a
        a.confidences.append(obs.confidence)
        a.observation_ids.add(obs.id)
        a.sources.add(obs.source_id)
        a.attributes.update(obs.attributes)
        rec = obs.document.retrieved_at
        if a.latest_recorded is None or rec > a.latest_recorded:
            a.latest_recorded = rec

    edges: list[CanonicalEdge] = []
    for key, a in acc.items():
        # Deterministic id derived from the dedup key (uuid5) → re-running reconciliation on the
        # same ledger yields byte-identical edge ids, which is what makes Tier 2 reproducible.
        edge_id = uuid.uuid5(_EDGE_NS, "|".join(key))
        temporal = Bitemporal(
            validity=a.validity,
            **({"recorded_at": a.latest_recorded} if a.latest_recorded else {}),
        )
        attrs = dict(a.attributes)
        # Cross-validation: record how many *independent sources* attest this edge.
        attrs["corroboration"] = str(len(a.sources))
        attrs["sources"] = ",".join(sorted(a.sources))
        edges.append(
            CanonicalEdge(
                id=edge_id,
                predicate=a.predicate,
                subject_id=a.subject_id,
                object_id=a.object_id,
                temporal=temporal,
                confidence=noisy_or(a.confidences),
                mode=RelationshipMode.OBSERVED,
                observation_ids=tuple(sorted(a.observation_ids, key=str)),
                attributes=attrs,
            )
        )
    report.conflicts.extend(_detect_conflicts(edges))
    return edges


# Predicate pairs that cannot both truly hold for the same subject→object.
_CONTRADICTIONS: tuple[tuple[Predicate, Predicate], ...] = (
    (Predicate.VOTED_FOR, Predicate.VOTED_AGAINST),
)


def _detect_conflicts(edges: list[CanonicalEdge]) -> list[str]:
    """Surface (don't silently resolve) inconsistencies for human review:
    contradictory predicates on the same pair, e.g. VOTED_FOR *and* VOTED_AGAINST."""
    by_pair: dict[tuple[UUID, UUID], set[Predicate]] = defaultdict(set)
    for e in edges:
        by_pair[(e.subject_id, e.object_id)].add(e.predicate)
    conflicts: list[str] = []
    for (s, o), preds in by_pair.items():
        for p1, p2 in _CONTRADICTIONS:
            if p1 in preds and p2 in preds:
                conflicts.append(f"contradiction {p1.value}/{p2.value} for {s}->{o}")
    return conflicts


def enrich_politician_label(
    entities: dict[UUID, CanonicalEntity], edges: list[CanonicalEdge]
) -> None:
    """A PERSON who is MEMBER_OF a COUNCIL is also labelled POLITICIAN (structural, not a judgment).

    Implemented as a label, not a separate node, so political actors keep one identity (vocab).
    """
    council_members: set[UUID] = {
        e.subject_id
        for e in edges
        if e.predicate is Predicate.MEMBER_OF
        and entities.get(e.object_id) is not None
        and entities[e.object_id].type is NodeType.COUNCIL
    }
    for pid in council_members:
        ent = entities.get(pid)
        if ent and ent.type is NodeType.PERSON and NodeType.POLITICIAN not in ent.extra_labels:
            entities[pid] = ent.model_copy(
                update={"extra_labels": frozenset({NodeType.POLITICIAN})}
            )
