# ADR-0006 — Site structure & progressive enhancement policy

**Status:** Accepted · **Date:** 2026-07 · **Extends:** ADR-0004/0005

## Context

A single findings.html behind a directory listing is not a tool that competes
nationally. Journalists need shareable per-finding URLs with social metadata;
citizens ask "what about MY MP?" (the most-demanded feature across the 125
personas); newsrooms subscribe to feeds, not bookmarks. And the strict
zero-JS rule, right for the evidence page, shouldn't forbid a 20-line filter
box on an index of 254 MPs.

## Decision

The bake emits a small static SITE, all self-contained files:

- `index.html` — the findings register (canonical entry; identical content also
  written to findings.html for stable links/tests).
- `befund/<id>.html` — one dossier page per finding, with OpenGraph/Twitter
  metadata so a shared link previews the claim + verdict (press shareability).
- `mps.html` — the member register: all current MPs, tie counts, links to the
  official biography, Lobbywatch profile and Wikidata, and which Befunde they
  appear in (the reverse index: "which findings involve my MP?").
- `feed.xml` — an Atom feed of findings for newsroom subscriptions.
- Shared identity (Swiss register design), nav, favicon (a red mark — NOT the
  Swiss cross, whose use is legally protected).

**Progressive-enhancement policy** (the GOV.UK principle):
1. Every page is fully functional with JavaScript disabled.
2. Evidence pages (index/findings/befund) remain strictly zero-JS — enforced by
   test; screenshots and archives stay canonical.
3. Utility pages (mps.html) may use ONE inline, dependency-free script (~30
   lines max, no network calls, no state) for pure convenience (table filter).
4. No frameworks, no bundlers, no external requests — ever.

## Consequences

- The no-<script> invariant stays on evidence pages; a new test allows the
  single marked inline filter on mps.html only.
- Every finding gains a canonical, citable, previewable URL.
- Roadmap (not this pass): baked SVG social-card images; German/French page
  chrome; per-MP pages if demand shows.
