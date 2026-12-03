"""SwissLobby provenance — evidence, source registry, and the confidence model.

Nothing enters the graph without a traceable origin. This package defines the source
registry, document references with content hashing, the immutable Observation record
(Tier 1), the extraction-method/confidence model, and the processing lineage chain.
"""

from sl_provenance.chain import ProvenanceChain, ProvenanceStep, StepKind
from sl_provenance.document import DocumentRef, sha256_hex
from sl_provenance.methods import ExtractionMethod, base_confidence
from sl_provenance.observation import EntityObservation, Observation, ObservedNode
from sl_provenance.sources import SOURCES, Source, SourceTier, get_source

__all__ = [
    "SOURCES",
    "DocumentRef",
    "EntityObservation",
    "ExtractionMethod",
    "Observation",
    "ObservedNode",
    "ProvenanceChain",
    "ProvenanceStep",
    "Source",
    "SourceTier",
    "StepKind",
    "base_confidence",
    "get_source",
    "sha256_hex",
]
