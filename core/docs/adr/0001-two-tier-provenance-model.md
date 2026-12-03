# ADR 0001 — Two-tier provenance model

- **Status:** accepted (2026-05-27)
- **Context:** The system must be reproducible, audit-safe, and keep fact strictly separate from
  derived analysis. The same fact arrives from multiple sources at differing confidence.

## Decision

Split storage into two tiers:

1. **Tier 1 — Observation ledger (Postgres, append-only, immutable).** One row per fact *as
   extracted from one source*, with full provenance. Never updated or deleted; corrections are new
   observations.
2. **Tier 2 — Canonical graph (Neo4j).** Built deterministically by a *versioned* reconciliation
   process from Tier 1 + entity-resolution output. Every canonical edge stores confidence,
   bitemporal validity, and back-references to the Tier-1 observation IDs that support it.

## Consequences

- **+** Tier 2 is reproducible from Tier 1 → re-run = identical graph = audit guarantee.
- **+** Fact (Tier 1) cannot be mutated by analytics (which read Tier 2 only).
- **+** Competing/conflicting claims are preserved and reconciled explicitly, not silently lost.
- **−** Two stores to operate; reconciliation must be deterministic and version-pinned.
- **−** A fact is "double-stored" (ledger + graph). Accepted: the graph is a cache of a decision,
  the ledger is the record.

## Alternatives rejected

- *Neo4j-only with reified Statement nodes*: pure but 3× query hops, harder viz, messier
  reconciliation.
- *Neo4j-only edges with provenance properties*: simplest but weak on audit/reproducibility and
  cannot cleanly hold competing claims.
