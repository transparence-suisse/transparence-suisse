# ADR-0004 — Metamorphosis: bake the evidence site, retire the SPA runtime

**Status:** Accepted · **Date:** 2026-06 · **Supersedes:** the incremental
view-pruning plan (program move #4)

## Context

A cold strategic re-evaluation of the *post-pivot* architecture found the pivot
(ADR-0001/0002) correct but its execution plan too conservative:

- The Findings view is a **runtime renderer for a build-time document**. Findings
  change only when the pipeline runs; fetching + rendering them in React at
  runtime is JIT where AOT is right (compilers: ahead-of-time; game engines:
  baked assets).
- The plan to prune 19 legacy views one commit at a time preserves the React
  runtime, the 3-backend client, and their maintenance forever — safety we
  already have via git (`improve/v2` keeps the full SPA).
- Own MP profile/browse views duplicate parlament.ch and Lobbywatch (Coase: do
  internally only what the market can't provide). **Link out, don't replicate.**
- **Verifiability gap found:** findings did not name the bloc members. A
  researcher must be able to check *which* MPs form a bloc, with links to the
  primary sources, or the finding is not verifiable. Group membership is factual
  (public tie + public vote) and, inside the ethics frame with right-of-reply,
  both defensible and required.

## Decision

The release artifact becomes a **baked, versioned folder** emitted by the
pipeline:

```
data package (~6 files incl. full vote matrix CSV.gz)
findings.json                      (schema evidence-layer/finding@1)
findings.html   ← baked at build time; ethics frame; per-finding bloc-member
                  lists, each member linking OUT to Lobbywatch / parlament.ch
METHODOLOGY.md
reproduction recipe
```

Execution order (additive first, destructive last, each gate-green):

1. Pipeline bakes `findings.html` (static, zero runtime JS) including bloc
   members with outbound source links; invariants tests extended to cover it.
2. Reproduction recipe + data-package manifest.
3. **One archival commit** removes the SPA runtime (views, 3-backend client,
   app path). Fully recoverable from `improve/v2`.

## Keep unchanged (survived the review)

Pipeline + enrichment loop, findings schema, seeded permutation test, ethics
gate, invariants tests, ADRs, METHODOLOGY, reviewed classifier cache, SQLite
history loader (future longitudinal findings). These are the product.

## Consequences

- Zero-runtime artifact: trivially hostable, screenshot-stable, meets
  "GitHub-presence" standards as a folder of verifiable files.
- React/Vite maintenance ends (or Vite survives only as a build tool).
- The upstream-to-Lobbywatch option is strengthened: the bake produces exactly
  the artifacts one would hand them.
