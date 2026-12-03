# ADR 0002 — Neutrality and the fact / derived boundary

- **Status:** accepted (2026-05-27)
- **Context:** Core non-negotiable principle — the system is a structural transparency tool, not a
  corruption detector, accusation engine, or moral-judgment system.

## Decision

Encode neutrality structurally, not just as policy:

1. **Fact lives only in Tier 1.** Derived/structural metrics live in a separate derived store and
   are always labelled `derived`. The API never returns a structural metric without that label.
2. **`observed` vs `inferred` flag** on every relationship. Inferred relationships are visually and
   programmatically distinct and always carry the inference method.
3. **No evaluative vocabulary in the schema.** Predicates describe structure (`BOARD_MEMBER_OF`,
   `SITS_ON_COMMITTEE`), never judgment (no "conflict", "suspicious", "risk").
4. **Analytics are descriptive.** Centrality, interlocking directorates, sector exposure, etc. are
   structural descriptors. Output copy is constrained to "the data shows X connections", never
   "X implies wrongdoing/bias/intent".
5. **LLM boundary.** LLMs may extract, normalize, summarize, and *suggest candidate* relationships
   only. They may not infer intent, generate accusations, or create unverified edges. NL queries
   compile to whitelisted parameterized Cypher templates.

## Consequences

- **+** Outputs are defensible and legally safer under FADP.
- **+** "Absence of an edge" is never presented as evidence of absence (self-declared sources are
  labelled incomplete).
- **−** Some "interesting" inferences are deliberately not made. Accepted.
