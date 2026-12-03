# ADR-0003 — The published dataset must reproduce every published finding

**Status:** Accepted · **Date:** 2026-06 · **Branch:** `redesign/evidence-layer`

## Context (discovered while building the evidence layer)

`scripts/build_findings.mjs` recomputes the flagship tie↔vote bloc analysis from
the **published** `public/data` files and produced only 2 weak/tentative findings
(bloc 1.13, 1.09). The legacy `tie_vote_correlation.json` shows 7 sectors up to
1.36 — but it was computed inside the ETL from the **full in-memory vote matrix**,
whereas the shipped `vote_records.json` is an **8,000-row sample**.

**The headline finding cannot be reproduced from the data we ship.** For a tool
whose mission is researcher-publishable insight, that is a disqualifying gap: an
unreproducible number is an allegation, not a finding.

## Decision

A claim may only be published if it is **reproducible from the published dataset**.
Concretely:

1. The conservative, reproducible `findings.json` (computed from published data)
   is the **source of truth** for publishable claims — even though it is weaker.
2. The legacy `tie_vote_correlation.json` (non-reproducible from published data)
   is **demoted**: not citable until reproducible.
3. **Next increment:** make the dataset complete enough — emit the full
   current-period vote matrix (raise/remove the 8,000-row cap; ship it as Parquet
   to keep it light) and recompute findings from it. Then the strong *and*
   reproducible numbers coincide.

## Consequence

This is the first invariant of the evidence layer, and it will be enforced in
CI (ADR-0002 step 4): **a finding whose numbers can't be regenerated from the
published files does not ship.** Honesty over headline strength.
