# rules

Publication rules for the monorepo, ported from Lobbyrinth v2's hard-won guards. Package `st_rules` (stdlib only; `--ledger` uses the `core/packages` libraries).

```
PYTHONPATH=rules python -m st_rules check [--ledger snapshot.json] [--root PATH]
```

Prints `RULE file:line message`; exit 1 on any violation except warnings.

| Rule | Source of truth | Notes |
|---|---|---|
| `retraction-forbid` | `harvest/scripts/data/retractions.json` | Case-insensitive substring, as in v2 `findings.test.mjs` ("a retraction is permanent"). Scans pages (the `site/` sources and a built `build/site/**/*.html`; the legacy `harvest/public/*.html` front end is retired), data (`harvest/public/data/*.json`, minus v2's exempt files that quote claims to refute them), and prose (README, CLAUDE, `docs/**` except `docs/merge/**`, harvest top-level and `harvest/docs/**` except `decisions/**`). Prose may opt out per line with `st-rules: quotes-retraction` on that or the previous line. |
| `layers` | `harvest/scripts/lib/layers.mjs` -> `st_rules/layers.json` | Regenerate with `python -m st_rules.port_layers` (needs node). Every file in `harvest/public/data` must be classified (except `datapackage.json`); retired files must not be there. |
| `no-person-ranking` | ADR-0008 | Person record (id key, first/last name, or name + person context) carrying a non-null score/rank/influence/risk/centrality/anomaly key. |
| `ledger-integrity` | `sl_ledger.snapshot` format | Only with `--ledger`: registered sources, content hash, edge types, no PERSON from `parl_access_register`/`internet_archive`, pseudonymous PERSON carries only `individual:<12 hex>`, unique content keys. |
| `numbers-in-prose` | warning | README numbers (3+ digits or `%`) found in no `harvest/public/data` JSON. Top 30. Coincidental matches hide drift; treat as a hint. |

Rules do not fix anything; they report. A file a rule cannot read or parse (damaged JSON, a broken gzip, a page that is not UTF-8) fails that rule with "cannot be read or parsed, so it was not checked": an unchecked file never counts as clean. Tests: `PYTHONPATH=rules pytest rules/tests`.
