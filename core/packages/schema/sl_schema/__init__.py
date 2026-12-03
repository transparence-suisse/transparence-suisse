"""SwissLobby shared schema — the contract every layer binds to.

Exposes the controlled vocabulary (node types, predicates, domain/range rules),
multilingual + bitemporal value types, and the canonical entity/edge models for
the Tier-2 graph. No evaluative/judgmental vocabulary lives here by design
(see ADR 0002).
"""

from sl_schema.canonical import (
    CanonicalEdge,
    CanonicalEntity,
    RelationshipMode,
)
from sl_schema.values import (
    Bitemporal,
    Confidence,
    Lang,
    LangString,
    ValidityPeriod,
)
from sl_schema.vocab import (
    BRIDGE_TYPES,
    GENERIC_PREDICATES,
    MANDATE_PREDICATES,
    ORG_TYPES,
    PREDICATE_SIGNATURES,
    TRIVIAL_HUBS,
    NodeType,
    Predicate,
    edge_is_allowed,
    is_substantive_org,
    validate_edge_types,
)

__all__ = [
    "BRIDGE_TYPES",
    "GENERIC_PREDICATES",
    "MANDATE_PREDICATES",
    "ORG_TYPES",
    "PREDICATE_SIGNATURES",
    "TRIVIAL_HUBS",
    "Bitemporal",
    "CanonicalEdge",
    "CanonicalEntity",
    "Confidence",
    "Lang",
    "LangString",
    "NodeType",
    "Predicate",
    "RelationshipMode",
    "ValidityPeriod",
    "edge_is_allowed",
    "is_substantive_org",
    "validate_edge_types",
]
