"""Controlled vocabulary for the knowledge graph.

Node types and predicates are deliberately *structural* — they describe institutional
relationships, never judgments (no "conflict", "risk", "suspicious"). See ADR 0002.

`PREDICATE_SIGNATURES` encodes the domain/range of every predicate so reconciliation can
reject structurally impossible edges before they ever reach the graph. This is a core
reliability guard: a malformed extraction cannot silently create a nonsensical edge.
"""

from __future__ import annotations

from enum import StrEnum


class NodeType(StrEnum):
    """Entity types in the canonical graph.

    The twelve types from the system spec, plus PARTY / PARLIAMENTARY_GROUP / COUNCIL,
    which are real structural entities required to model Swiss parliamentary data
    faithfully. A natural person is always ``PERSON``; political status is expressed via
    the ``POLITICIAN`` secondary label (see ``CanonicalEntity.extra_labels``), not a
    separate identity, to avoid duplicate persons.
    """

    PERSON = "PERSON"
    POLITICIAN = "POLITICIAN"  # used as a secondary label on a PERSON
    COMPANY = "COMPANY"
    FOUNDATION = "FOUNDATION"
    ASSOCIATION = "ASSOCIATION"
    # Provisional org of unknown subtype (e.g. an org named in an interest declaration
    # before it is resolved against Zefix). Honest placeholder — never guess a subtype.
    ORGANIZATION = "ORGANIZATION"
    COMMITTEE = "COMMITTEE"
    PARLIAMENTARY_VOTE = "PARLIAMENTARY_VOTE"
    # A piece of parliamentary business: motion, interpellation, postulate, parliamentary
    # initiative, etc. (Swiss "Geschäft"). Authored / co-signed by parliamentarians.
    PARLIAMENTARY_BUSINESS = "PARLIAMENTARY_BUSINESS"
    PROCUREMENT_CONTRACT = "PROCUREMENT_CONTRACT"
    AGENCY = "AGENCY"
    MEDIA_SOURCE = "MEDIA_SOURCE"
    ADDRESS = "ADDRESS"
    INDUSTRY_SECTOR = "INDUSTRY_SECTOR"
    # Structural entities needed for Swiss parliamentary modelling:
    PARTY = "PARTY"
    PARLIAMENTARY_GROUP = "PARLIAMENTARY_GROUP"
    COUNCIL = "COUNCIL"
    # Added in the swiss-transparency merge (Lobbyrinth v2 layers):
    # a federal consultation procedure (Vernehmlassung, VlG).
    CONSULTATION = "CONSULTATION"
    # A federal vote campaign that files political-finance disclosures (EFK, Art. 76b ff. BPR).
    CAMPAIGN = "CAMPAIGN"
    # A natural-person donor known only by the pseudonym the source/harvester assigned.
    # Never a PERSON: excluded from person resolution and person counts by construction.
    PSEUDONYMOUS_DONOR = "PSEUDONYMOUS_DONOR"


# Organisation-like targets reused across several predicate signatures. Includes the
# provisional ORGANIZATION so unresolved orgs are still valid edge endpoints.
_ORGS: frozenset[NodeType] = frozenset(
    {
        NodeType.COMPANY,
        NodeType.FOUNDATION,
        NodeType.ASSOCIATION,
        NodeType.AGENCY,
        NodeType.ORGANIZATION,
    }
)


class Predicate(StrEnum):
    """Edge types. The spec's twelve, plus two purely structural classification edges
    (``LOCATED_AT``, ``CLASSIFIED_IN``) without which the ADDRESS and INDUSTRY_SECTOR
    node types would be unreachable. Both are non-evaluative classifications and carry
    provenance like any other edge.
    """

    BOARD_MEMBER_OF = "BOARD_MEMBER_OF"
    MEMBER_OF = "MEMBER_OF"
    CONSULTANT_FOR = "CONSULTANT_FOR"
    SHAREHOLDER_OF = "SHAREHOLDER_OF"
    PARTICIPATES_IN = "PARTICIPATES_IN"
    SITS_ON_COMMITTEE = "SITS_ON_COMMITTEE"
    HAS_MANDATE_IN = "HAS_MANDATE_IN"
    VOTED_FOR = "VOTED_FOR"
    VOTED_AGAINST = "VOTED_AGAINST"
    # Legislative authorship of a piece of parliamentary business (person → business).
    AUTHORED = "AUTHORED"
    CO_SIGNED = "CO_SIGNED"
    RECEIVED_CONTRACT = "RECEIVED_CONTRACT"
    ASSOCIATED_WITH = "ASSOCIATED_WITH"
    MENTIONED_IN = "MENTIONED_IN"
    # Structural classification edges (additions to the spec, documented above):
    LOCATED_AT = "LOCATED_AT"
    CLASSIFIED_IN = "CLASSIFIED_IN"
    # Merge additions (structural, non-evaluative):
    # MP sponsors an Art. 69 ParlG building pass for someone representing an organisation.
    # The pass holder (often a private individual) is deliberately NOT a node (data minimisation).
    SPONSORS_ACCESS_FOR = "SPONSORS_ACCESS_FOR"
    # Organisation runs the secretariat of an Art. 63 ParlG parliamentary group.
    PROVIDES_SECRETARIAT = "PROVIDES_SECRETARIAT"
    # Occupation register: person is employed by an organisation (not a mandate).
    EMPLOYED_BY = "EMPLOYED_BY"
    # Disclosed political-finance contribution (EFK). Natural-person donors stay pseudonymous.
    CONTRIBUTED_TO = "CONTRIBUTED_TO"
    # A procurement contract was awarded by a public body.
    AWARDED_BY = "AWARDED_BY"
    # Consultation: issuing body, invited addressees, actual respondents.
    ISSUED_BY = "ISSUED_BY"
    INVITED_TO = "INVITED_TO"
    RESPONDED_TO = "RESPONDED_TO"


# --- Canonical reusable sets (single source of truth; import these, never re-define) ---
# Organisation-like node types. Public alias of the internal `_ORGS` used in predicate signatures,
# so ingestion / resolution / analytics all agree on what "an organisation" is.
ORG_TYPES: frozenset[NodeType] = _ORGS

# Universal-hub memberships: PARTY / COUNCIL / PARLIAMENTARY_GROUP. These nodes connect almost
# everyone (every MP is in a party + a chamber + a group), so leaving them in a "who is connected
# to whom" projection collapses every pair into a structurally vacuous 2-hop walk. The analytics
# layer (path, ego, interlock) and the API layer (network helpers) both need to know which types
# are hubs; expose it here so the constant has exactly one home.
TRIVIAL_HUBS: frozenset[NodeType] = frozenset(
    {NodeType.COUNCIL, NodeType.PARTY, NodeType.PARLIAMENTARY_GROUP}
)

# Org-like endpoints that DO carry bridging signal — substantive bodies + parliamentary committees.
# Used by network/path/ego computations to filter "what counts as a meaningful 1-hop neighbour".
BRIDGE_TYPES: frozenset[NodeType] = frozenset(ORG_TYPES | {NodeType.COMMITTEE})


def is_substantive_org(t: NodeType) -> bool:
    """True for org-like types that aren't a universal hub. Use this everywhere we ask
    "is the object on this edge a meaningful organisational tie?"."""
    return t in ORG_TYPES and t not in TRIVIAL_HUBS


# Person→organisation relationships that count as a "mandate" for overlap/exposure/centrality
# analysis. Defined ONCE here: previously this set was copied into several analytics modules and had
# already drifted (some omitted SHAREHOLDER_OF), silently making metrics inconsistent.
MANDATE_PREDICATES: frozenset[Predicate] = frozenset(
    {
        Predicate.BOARD_MEMBER_OF,
        Predicate.HAS_MANDATE_IN,
        Predicate.CONSULTANT_FOR,
        Predicate.MEMBER_OF,
        Predicate.PARTICIPATES_IN,
        Predicate.SHAREHOLDER_OF,
    }
)


class _Signature:
    """Allowed (subject types, object types) for a predicate. Frozen sets so a single
    definition is shared and cannot be mutated at runtime."""

    __slots__ = ("objects", "subjects")

    def __init__(self, subjects: frozenset[NodeType], objects: frozenset[NodeType]) -> None:
        self.subjects = subjects
        self.objects = objects


# Domain/range of every predicate. `ASSOCIATED_WITH` is intentionally permissive — it is the
# lowest-specificity edge and should only be used when nothing more specific applies.
PREDICATE_SIGNATURES: dict[Predicate, _Signature] = {
    Predicate.BOARD_MEMBER_OF: _Signature(frozenset({NodeType.PERSON}), _ORGS),
    Predicate.MEMBER_OF: _Signature(
        frozenset({NodeType.PERSON}),
        frozenset(
            {
                NodeType.ASSOCIATION,
                NodeType.FOUNDATION,
                NodeType.ORGANIZATION,
                NodeType.PARTY,
                NodeType.PARLIAMENTARY_GROUP,
                NodeType.COMMITTEE,
                NodeType.COUNCIL,
            }
        ),
    ),
    Predicate.CONSULTANT_FOR: _Signature(frozenset({NodeType.PERSON}), _ORGS),
    Predicate.SHAREHOLDER_OF: _Signature(
        frozenset({NodeType.PERSON, NodeType.COMPANY, NodeType.FOUNDATION}),
        frozenset({NodeType.COMPANY}),
    ),
    Predicate.PARTICIPATES_IN: _Signature(
        frozenset({NodeType.PERSON, *(_ORGS)}),
        frozenset({NodeType.ASSOCIATION, NodeType.COMMITTEE, NodeType.FOUNDATION}),
    ),
    Predicate.SITS_ON_COMMITTEE: _Signature(
        frozenset({NodeType.PERSON}), frozenset({NodeType.COMMITTEE})
    ),
    Predicate.HAS_MANDATE_IN: _Signature(frozenset({NodeType.PERSON}), _ORGS),
    Predicate.VOTED_FOR: _Signature(
        frozenset({NodeType.PERSON}), frozenset({NodeType.PARLIAMENTARY_VOTE})
    ),
    Predicate.VOTED_AGAINST: _Signature(
        frozenset({NodeType.PERSON}), frozenset({NodeType.PARLIAMENTARY_VOTE})
    ),
    Predicate.AUTHORED: _Signature(
        frozenset({NodeType.PERSON}), frozenset({NodeType.PARLIAMENTARY_BUSINESS})
    ),
    Predicate.CO_SIGNED: _Signature(
        frozenset({NodeType.PERSON}), frozenset({NodeType.PARLIAMENTARY_BUSINESS})
    ),
    Predicate.RECEIVED_CONTRACT: _Signature(
        frozenset({NodeType.COMPANY, NodeType.FOUNDATION, NodeType.ASSOCIATION}),
        frozenset({NodeType.PROCUREMENT_CONTRACT}),
    ),
    Predicate.MENTIONED_IN: _Signature(
        frozenset(set(NodeType) - {NodeType.MEDIA_SOURCE}),
        frozenset({NodeType.MEDIA_SOURCE}),
    ),
    Predicate.LOCATED_AT: _Signature(
        frozenset({NodeType.PERSON, *_ORGS}), frozenset({NodeType.ADDRESS})
    ),
    Predicate.CLASSIFIED_IN: _Signature(
        frozenset({*_ORGS, NodeType.PROCUREMENT_CONTRACT}),
        frozenset({NodeType.INDUSTRY_SECTOR}),
    ),
    # --- Merge additions ---
    Predicate.SPONSORS_ACCESS_FOR: _Signature(frozenset({NodeType.PERSON}), _ORGS),
    Predicate.PROVIDES_SECRETARIAT: _Signature(
        _ORGS, frozenset({NodeType.PARLIAMENTARY_GROUP})
    ),
    Predicate.EMPLOYED_BY: _Signature(frozenset({NodeType.PERSON}), _ORGS),
    Predicate.CONTRIBUTED_TO: _Signature(
        frozenset({NodeType.PERSON, NodeType.PSEUDONYMOUS_DONOR, *_ORGS}),
        frozenset({NodeType.PARTY, NodeType.CAMPAIGN}),
    ),
    Predicate.AWARDED_BY: _Signature(
        frozenset({NodeType.PROCUREMENT_CONTRACT}), frozenset({NodeType.AGENCY})
    ),
    Predicate.ISSUED_BY: _Signature(
        frozenset({NodeType.CONSULTATION}), frozenset({NodeType.AGENCY})
    ),
    Predicate.INVITED_TO: _Signature(
        frozenset({*_ORGS, NodeType.PARTY}), frozenset({NodeType.CONSULTATION})
    ),
    Predicate.RESPONDED_TO: _Signature(
        frozenset({*_ORGS, NodeType.PARTY}), frozenset({NodeType.CONSULTATION})
    ),
    # Permissive generic edge.
    Predicate.ASSOCIATED_WITH: _Signature(frozenset(NodeType), frozenset(NodeType)),
}

# Predicates whose endpoints are not type-constrained; flagged so callers can warn when a
# more specific predicate should have been used.
GENERIC_PREDICATES: frozenset[Predicate] = frozenset({Predicate.ASSOCIATED_WITH})


def edge_is_allowed(predicate: Predicate, subject: NodeType, object_: NodeType) -> bool:
    """Return whether an edge of ``predicate`` may connect ``subject`` → ``object_``."""
    sig = PREDICATE_SIGNATURES[predicate]
    return subject in sig.subjects and object_ in sig.objects


def validate_edge_types(predicate: Predicate, subject: NodeType, object_: NodeType) -> None:
    """Raise ``ValueError`` if ``subject`` →[predicate]→ ``object_`` is structurally invalid."""
    if not edge_is_allowed(predicate, subject, object_):
        sig = PREDICATE_SIGNATURES[predicate]
        raise ValueError(
            f"Invalid edge {subject} -[{predicate}]-> {object_}. "
            f"Allowed subjects={sorted(s.value for s in sig.subjects)}, "
            f"objects={sorted(o.value for o in sig.objects)}."
        )
