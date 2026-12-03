# Architecture Overview

SwissLobby maps verified institutional relationships in Switzerland as a knowledge graph.
The design is dominated by one requirement: **accuracy and reliability you can audit.**
Everything below follows from that.

## The two-tier model

```
                 ┌──────────────────────────────────────────────────────────┐
   SOURCES       │  Parliament OData · Zefix REST · Lobbywatch · simap · SOGC │
                 └──────────────────────────────────────────────────────────┘
                                          │  connectors (services/ingestion)
                                          ▼
   TIER 1   ┌───────────────────────────────────────────────────────────────┐
  (FACT)    │  OBSERVATION LEDGER  —  Postgres, append-only, immutable        │
            │  one row per fact AS EXTRACTED from one source, with full        │
            │  provenance (document ref + hash, method, confidence, ts).      │
            └───────────────────────────────────────────────────────────────┘
                                          │  entity resolution (services/resolution, Splink)
                                          │  + reconciliation (services/reconciliation)
                                          ▼
   TIER 2   ┌───────────────────────────────────────────────────────────────┐
 (DERIVED)  │  CANONICAL GRAPH  —  Neo4j                                       │
            │  resolved entities, reconciled edges; every edge carries        │
            │  confidence, bitemporal validity, and back-refs to Tier-1 IDs.  │
            └───────────────────────────────────────────────────────────────┘
                                          │  analytics (services/analytics, Neo4j GDS)
                                          ▼
            ┌───────────────────────────────────────────────────────────────┐
            │  STRUCTURAL METRICS  —  centrality, interlocking directorates,  │
            │  sector exposure, communities. DESCRIPTIVE ONLY. Never written  │
            │  back as fact; always labelled derived.                         │
            └───────────────────────────────────────────────────────────────┘
                                          │  apps/api (FastAPI, local analysis only)
                                          ▼
                          query · entity profiles · evidence panels
```

### Why two tiers

- **Reproducibility.** Tier 2 is a pure function of `(immutable Tier-1 observations + versioned
  reconciliation rules)`. Re-running reconciliation yields a byte-identical graph. That is the
  audit guarantee.
- **Fact vs derived, enforced structurally.** "Fact" only ever lives in Tier 1. Analytics read
  Tier 2 and write only to a separate derived store — they can never mutate facts.
- **Competing claims.** The same relationship often arrives from several sources at different
  confidence. The ledger keeps *every* observation; reconciliation reconciles them with an
  explicit, inspectable strategy instead of silently overwriting.

## Provenance is mandatory

No edge exists without traceable evidence. Every Tier-1 observation and every Tier-2 edge records:
source origin, document reference + content hash, extraction method (rule-based / LLM-assisted /
manually verified), confidence (0–1), temporal validity, and whether the relationship is **observed**
or **inferred**. See [packages/provenance](../../packages/provenance).

## Bitemporality

Edges track two time axes:
- **Validity time** — when the relationship held in the real world (`valid_from` / `valid_to`).
- **Transaction time** — when *we* learned/recorded it (`recorded_at`).

This makes historical role changes and reproducible "as-of" queries first-class.

## Entity resolution (full probabilistic, from v1)

- **Companies** anchor on the universal `UID` (CHE-###.###.###) — deterministic, high confidence.
- **Federal parliamentarians** anchor on the stable Parliament `PersonNumber`.
- The genuinely hard, **cross-domain** person matching (e.g. an MP ↔ a director named in an SOGC
  gazette publication) uses Splink: multilingual blocking, phonetic + token similarity, contextual
  features (shared mandates, party, canton, temporal overlap), clustering, a **human review queue**
  for mid-confidence pairs, and **reversible** merge records (source identities are never destroyed).

See [docs/adr/0003-entity-resolution-strategy.md](../adr/0003-entity-resolution-strategy.md).

## AI usage boundary

LLMs are used only for entity extraction, multilingual normalization, document summarization, and
*candidate* relationship suggestion. They never infer intent, generate accusations, or create edges
that aren't verified against a source. NL queries compile to **parameterized Cypher templates** from
a whitelist — never free-form model-generated Cypher.

## Component map

| Layer | Path | Tech |
|---|---|---|
| Ingestion | `services/ingestion` | Python, httpx, swissparlpy |
| Observation ledger | `packages/schema` + Postgres | SQLAlchemy / Alembic |
| Entity resolution | `services/resolution` | Splink, rapidfuzz, phonetics |
| Reconciliation | `services/reconciliation` | Python → Neo4j driver |
| Canonical graph | Neo4j | Cypher, constraints |
| Analytics | `services/analytics` | Neo4j GDS |
| API | `apps/api` | FastAPI |
| Frontend | (retired) | The published reader is the static site in `site/` at the repository root |
