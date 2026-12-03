# Guide for agents

Monorepo: `core/` (SwissLobby, Python/uv), `harvest/` (Lobbyrinth v2, Node ESM), plus `adapters/`, `rules/`, `measures/`, `release/` (new, empty), `site/` (planned). Plan: `docs/merge/MERGE_PLAN.md`.

## Rules (non-negotiable)
1. No scoring or ranking of persons; persons only named on facts two registers state outright.
2. Every published number comes from a data file.
3. Retracted sentences are forbidden (retraction ledger).
4. Release is allowlist-only; raw data and `db/` never ship.
5. Every base rate names the claim it refutes.

Never import `harvest/scripts/lib/metrics.mjs::influenceScore` or retired producers. Never run `build_findings.mjs` in CI.

## Tests
- core: `uv sync` in `core/`, then `pytest core/packages core/services core/apps -q`
- harvest: `cd harvest && npm ci && npx vitest run`

`harvest/db` is a gitignored symlink to the local cache; do not commit or copy it. Never commit `.env`, keys or credentials.
