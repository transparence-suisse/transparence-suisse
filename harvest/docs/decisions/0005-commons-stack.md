# ADR-0005 — The Commons Stack: re-found the observatory on public infrastructure

**Status:** Accepted (buildable now; the public flip stays a human decision)
**Date:** 2026-07 · **Extends:** ADR-0002/0004, docs/COMPOSITION.md

## Context

Granted full freedom from prior constraints, the question was: if the observatory
were founded today, what would it run on? Research verified that every
operational component we planned to build or maintain ourselves already exists
as free, maintained, public infrastructure:

- **Datasette Lite** runs entirely in the browser (WebAssembly), loads CSVs
  straight from GitHub raw URLs (CORS included), supports SQL joins across
  multiple files — a complete data-exploration UI we never have to build or
  maintain.
- **Zenodo's GitHub integration** automatically archives every GitHub release
  and mints a citable, versioned DOI (plus a concept-DOI for the evolving
  dataset) — academic citability for free.
- **Popolo** is the international open civic-data standard (mySociety /
  EveryPolitician, basis of Open Civic Data) for people/organizations/
  memberships — aligning our schema makes the data interoperable with the
  global civic-tech ecosystem, alongside Wikidata IDs (P1307/P8474) as the
  person spine.

## Decision

GitHub becomes the **operating system of the observatory**, not its afterthought:

| Function | Implementation | Replaces |
|---|---|---|
| Scheduled heartbeat | GitHub Actions (weekly refetch→findings→bake; later daily SHAB scan) with **public run logs** — the observatory's own operations are radically transparent | ad-hoc manual runs |
| Versioned, citable releases | GitHub Releases + Zenodo auto-DOI + Frictionless datapackage.json | "figure out citability later" |
| Distribution | GitHub Pages serves findings.html + the data package | any hosting question |
| Exploration UI | **Datasette Lite links** pointing at our published CSVs | the entire SPA, the local API server, dev:full mode, all future UI work |
| Right of reply / corrections | GitHub Issues with templates | the promised-but-unbuilt corrections workflow |
| Interop | Popolo-aligned columns + Wikidata IDs in the data package | bespoke schema |

**What remains uniquely ours (the whole product):** the ETL + enrichment loop,
the hardened statistics (party-matched, dossier-clustered, Bonferroni), the
findings schema + invariants tests, the baked evidence page, METHODOLOGY and
the ethics gates. Everything else is someone else's excellent, maintained tool.

## Consequences

- ADR-0004's archival deletion **widens**: SPA runtime, 3-backend client, local
  API server and dev:full all go; findings.html + Datasette Lite links are the
  interface. (All recoverable from `improve/v2`.)
- The repo itself must meet publication standards (it now largely does:
  methodology, ethics, reproducibility, tests, ADRs, honest READMEs).
- **The public flip (push + Pages + Zenodo hookup) is a single human decision**
  reserved for the maintainer. Everything is built and rehearsed locally until then.
- Non-goals: no custom backend, no runtime LLM, no self-hosted anything.

## Build order

1. datapackage.json (Frictionless) + Popolo/Wikidata column alignment +
   Datasette Lite links baked into findings.html.
2. Actions workflow: refresh → findings → bake → (on release) data package.
3. Issue templates: correction / right-of-reply / new-lead.
4. Archival deletion of the SPA runtime (ADR-0004 step 3, widened).
5. On the human "go": push, enable Pages, connect Zenodo.
