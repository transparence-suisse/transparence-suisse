# Transparence Suisse

Was Schweizer Register über Einfluss, Interessen und öffentliches Geld festhalten und was nicht.

This project links public Swiss registers: the parliamentary interest register, access badges, parliamentary groups, consultations, federal and cantonal procurement, party finance and the intercantonal conferences. From them it measures **structure**, not suspicion. Each published number comes from a data file. Each base rate names the claim it tests. The main product is the documented **register gaps**: what Swiss registers do not record, the evidence for each gap, a reform proposal, and the earlier reform attempts in parliament.

What this project does **not** do: it does not score, rank or accuse persons. Persons are named only on facts that two official registers state outright. Private individuals (pass holders, secretariat staff, interest representatives, sole-trader suppliers) are never published.

## Layout

| Directory | Contents |
|---|---|
| `core/` | Python core: schema, provenance, observation ledger, entity resolution |
| `harvest/` | Node harvesters for the public sources (`harvest/public/data/`) |
| `adapters/` | Map harvested files to ledger observations |
| `measures/` | Measurements (`measure/*@1` envelopes) and the register-gaps layer (`docs/gaps/README.md`) |
| `rules/` | Publication rules, enforced in CI (`python -m st_rules check`) |
| `release/` | Allowlist-only release bundle, datasheet, accuracy audit, corrections log, link adjudication |
| `site/` | Static bilingual site (DE/FR), built only from the release bundle |
| `kit/` | Gemeinde-Kit: request templates and cantonal transparency rules for local checks |

## Build

```bash
cd core && uv sync && cd ..
export PYTHONPATH=release:rules:measures
core/.venv/bin/python -m st_measures.cli
core/.venv/bin/python -m st_adapters.cli --out build/ledger.json
core/.venv/bin/python -m st_rules check --ledger build/ledger.json
core/.venv/bin/python site/build.py --rebuild-bundle
python -m http.server -d build/site
```

Tests: see `.github/workflows/ci.yml`. The test suites are core, adapters, rules, measures, release, site and harvest (vitest).

## The five rules

1. No scoring or ranking of persons. Persons are named only on facts two registers state outright.
2. Every published number comes from a data file.
3. Retracted sentences are forbidden (retraction ledger, `harvest/scripts/data/retractions.json`).
4. Release is allowlist-only. Raw data and caches never ship.
5. Every base rate names the claim it tests or refutes.

Corrections: `docs/CORRECTIONS.md`. Method and limits of each measurement: `docs/measures/`. Link quality: `docs/merge/link_tiers.md`, `docs/merge/adjudication.md`.

## Reporting errors and privacy concerns

- A wrong number, record or source: open an issue (no personal data in issues).
- Anything about a natural person, and any security problem: use the private report form described in
  [SECURITY.md](SECURITY.md). Such records are withheld first and checked afterwards.

## Licences

See `LICENSE.md`. In short: code is MIT, except `core/`, which is AGPL-3.0-or-later. Data and texts are CC BY-SA 4.0 (they include current Lobbywatch data, CC BY-SA 4.0), with the source notices listed there.
