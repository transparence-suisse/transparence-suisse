"""SwissLobby entity resolution — deterministic anchoring + explainable probabilistic matching."""

from sl_resolution.cluster import ConfidenceBands, ReviewItem, UnionFind
from sl_resolution.evaluation import (
    Metrics,
    calibrate_threshold,
    evaluate,
    load_gold_pairs,
)
from sl_resolution.resolver import (
    EntityCluster,
    EntityResolver,
    Mention,
    LINK_TIERS,
    PUBLISHABLE_TIERS,
    ResolutionResult,
    link_tier,
    mention_key,
    org_features,
    person_features,
)
from sl_resolution.scoring import (
    Comparison,
    FellegiSunterScorer,
    MatchScore,
    build_org_scorer,
    build_person_scorer,
)
from sl_resolution.text import (
    cologne,
    fold,
    jaro_winkler,
    normalize_org,
    normalize_person,
    surname_token,
)
from sl_resolution.zefix import (
    UID_SCHEME,
    InMemoryZefixIndex,
    LindasZefixIndex,
    ZefixIndex,
    ZefixMatch,
    ZefixRecord,
    resolve_org,
)

__all__ = [
    "LINK_TIERS",
    "PUBLISHABLE_TIERS",
    "link_tier",
    "UID_SCHEME",
    "Comparison",
    "ConfidenceBands",
    "EntityCluster",
    "EntityResolver",
    "FellegiSunterScorer",
    "InMemoryZefixIndex",
    "LindasZefixIndex",
    "MatchScore",
    "Mention",
    "Metrics",
    "ResolutionResult",
    "ReviewItem",
    "UnionFind",
    "ZefixIndex",
    "ZefixMatch",
    "ZefixRecord",
    "build_org_scorer",
    "build_person_scorer",
    "calibrate_threshold",
    "cologne",
    "evaluate",
    "fold",
    "jaro_winkler",
    "load_gold_pairs",
    "mention_key",
    "normalize_org",
    "normalize_person",
    "org_features",
    "person_features",
    "resolve_org",
    "surname_token",
]
