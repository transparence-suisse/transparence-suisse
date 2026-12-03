# ADR 0003 — Entity resolution strategy

- **Status:** accepted (2026-05-27)
- **Context:** Multilingual (DE/FR/IT/EN) Swiss data; people lack a universal ID while companies
  have one (`UID`). Cross-domain person matching is the hardest accuracy problem.

## Decision

Layered resolution, anchors first, full probabilistic from v1:

1. **Deterministic anchors (confidence 1.0).**
   - Companies → `UID` (CHE-###.###.###).
   - Federal parliamentarians → Parliament `PersonNumber`.
2. **Probabilistic resolution (Splink)** for everything unanchored (e.g. directors in SOGC gazette):
   - **Normalization:** unicode-fold, lowercase, strip titles, handle DE/FR/IT name orderings,
     particle handling (von/de/della), nickname/diminutive maps.
   - **Blocking:** on normalized surname phonetic key + birth-year (when present) + canton.
   - **Comparisons:** Jaro-Winkler/token-set on names, date-of-birth, shared mandates/orgs, party,
     canton, temporal overlap of roles.
   - **Model:** Fellegi–Sunter via Splink → per-pair match weight + probability (explainable).
   - **Clustering:** connected components above the auto-merge threshold.
3. **Confidence bands:**
   - `≥ auto_merge` → merged automatically, recorded with the match weight.
   - `review_low ≤ p < auto_merge` → **human review queue**, not merged until adjudicated.
   - `< review_low` → kept separate.
4. **Reversibility & audit.** Merges are records (cluster → members + weights + decision +
   reviewer), never destructive. Source identities persist; any merge can be undone and
   reconciliation re-run.

## Consequences

- **+** Explainable per the explainability mandate (Splink exposes match weights).
- **+** No irreversible identity merges without an audit trail.
- **−** Human review queue needs operator tooling. Accepted; quality over coverage.
