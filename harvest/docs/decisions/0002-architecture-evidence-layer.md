# ADR-0002 — Architecture: pipeline → evidence layer → thin renderer

**Status:** Accepted · **Date:** 2026-06 · **Supersedes:** the SPA-first design

## Decision

Restructure around a compiler-style architecture:

```
SOURCES            EVIDENCE LAYER (the IR, the product)        THIN BACK-ENDS
parlament.ch  ─┐                                            ┌─ static viewer
Lobbywatch    ─┼─►  versioned, source-linked findings &     ├─ data package (release)
EFK           ─┘     dataset — every row carries:           ├─ upstream → Lobbywatch
                       value + provenance(source URL)        └─ notebooks
                       + uncertainty + caveats
                       + outlier-vs-militia-norm framing
```

The **evidence layer** — not the UI — is the artifact. A "finding" is a
first-class object: a claim, its method, the underlying records (with links),
its sample sizes and uncertainty, and explicit caveats. The flagship is the
tie↔vote bloc analysis (the one genuinely novel asset).

## Principles (borrowed from other fields)

- **Compilers:** front-end (fetch) → IR (findings/dataset) → back-ends (renderers).
  Logic lives in the pipeline; renderers can only render.
- **Databases:** derived facts are materialised with lineage; no recompute in views.
  (Root-causes the "slice-as-total" bug class that recurred all session.)
- **Reproducible builds (Nix):** each dataset version is frozen and citable.
- **Distributed systems:** reference, don't replicate — link to Lobbywatch as the
  source of truth for ties rather than re-hosting their graph.
- **Biology (apoptosis):** stale data auto-flags; the dataset decays visibly.

## What changes (deliberately, in later ADR'd steps — not yet)

- **Delete** the composite influence/capture scores (no construct validity).
- **Reframe** "Conflict Detector" → outliers/evidence; remove algorithmic verdicts.
- **Delete** monitoring/alerts and d3-as-analysis (decorative, no inferential claim).
- **Demote** the 3-backend abstraction + local SQLite server; one dataset suffices.
- **Demote** the SPA to a thin renderer over the evidence layer (or retire it).

Each deletion is a separate, reviewed, gate-green commit — never a demolition.

## First increments (additive, no deletion, no network re-fetch)

1. `scripts/build_findings.mjs` — recompute the bloc analysis from local data
   into `public/data/findings.json`, where each finding carries claim, method,
   sample sizes, a strength tag, caveats, and source links. **(this step)**
2. Surface the existing `source_document` provenance that mandates already carry.
3. Add a permutation/significance test to each finding (the statistician/
   epidemiologist rigor bar) — next.
4. Invariants suite: a published claim without provenance fails CI.
