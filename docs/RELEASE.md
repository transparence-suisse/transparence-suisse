# Release

How a release bundle is built. Everything is local: the pipeline writes a folder and a zip under `build/release/` and uploads nothing.

```
python -m st_release.publish --version v2026-12-01 [--out build/release] [--allow-dirty]
python -m st_release.publish --verify build/release/v2026-12-01     # re-hash a bundle against its manifest
```

Needs the Python environment of `core/` with `release/`, `rules/` and `measures/` installed (see CI), a ledger at `build/ledger.json` (`python -m st_adapters.cli --out ../build/ledger.json`) and measurement envelopes in `build/measures/` (`python -m st_measures.cli`).

## Gates (the build stops at the first failure)

1. `python -m st_rules check --ledger build/ledger.json` returns 0.
2. Every envelope in `build/measures/*.json` loads and passes `Measurement.validate()` (names the claim it tests, has a base rate, caveats, known sources, no verdict words).
3. The git working tree is clean. `--allow-dirty` is for development: it is recorded in `MANIFEST.json` (`dirty`, `allow_dirty`, `dirty_files`) and stated in the datasheet.
4. `st_release/allowlist.json` validates (below).
4a. Every shipped harvest file has a table schema in `st_release/schemas.json` (Frictionless Table Schema) and matches it: field types, required values, ISO dates, minimums, unique keys. Fields are closed, so a field the schema does not list stops the release: new data, possibly about persons, needs a reviewed schema change first. `python -m st_release.schema_check` runs the same check; CI and the monthly refresh run it too. The schemas ship in the bundle as `data/harvest/schemas.json`.
5. After the build: no retracted sentence in any shipped Markdown file, `docs/CORRECTIONS.md` lists every retraction, the allowlist and the bundle match exactly, and the bundle verifies against its own manifest.

## Allowlist-only (CLAUDE.md rule 4)

`st_release/allowlist.json` lists every file that may ship, one entry per file, with a reason. No globs. An entry is a `repo` file, a `build` file (under `build/`), or a `generated` file produced by the pipeline. Anything not listed never ships.

Validation rules:

- A hard denylist wins over the allowlist: a path is refused if any component is `db`, `cache`, `raw`, `snapshots`, `.git`, `node_modules`, `.venv`; if the name matches `.env*`, `*.pem`, `*.key`, `credentials*`, `*.sqlite`, `*.duckdb`, `*.db`; if it is `build/ledger.json` (the unredacted ledger); or if it is absolute or leaves the repository. Both `source` and `dest` are checked. Symlinked sources are refused.
- Harvest files must be in layer `record` in `rules/st_rules/layers.json`. `lead` and `retired` never ship.
- Files flagged `reproducible_from_published_data: false` in `harvest/public/data/datapackage.json` ship only with an explicit `waiver` text. None has one in the current allowlist.
- Each entry needs a reason.

`excluded_with_reason` in the same file records what was considered and held back, and why (for example files that name private individuals, or large tables nothing cites yet). It documents decisions; it grants nothing.

## What the bundle contains

| path | what |
|---|---|
| `data/ledger_public.json.gz` | public ledger export |
| `data/measures/*.json` | measurement envelopes |
| `data/harvest/*.json` | allowlisted record-layer files |
| `data/harvest/schemas.json` | their table schemas |
| `docs/gaps/README.md` | register gaps layer |
| `docs/CORRECTIONS.md` | public correction log |
| `DATASHEET.md` | sources and licences, coverage, gaps, ethics, how to report an error |
| `COVERAGE.json` | machine-readable counts per source, predicate, node type, cited document hash |
| `ACCURACY.md` | sampled accuracy audit |
| `MANIFEST.json` | version, git commit, time, dirty flag, sha256 and size of every other file |

The zip holds the same files under a top folder named after the version. The build is deterministic for a given commit, ledger and time stamp (gzip and zip carry no timestamps), so `shasum -a 256` on two builds can be compared.

### Public ledger export

From `build/ledger.json`:

- Observation `raw` payloads are dropped. Provenance stays: source id, document URI, content hash, retrieval time, source record id, extraction method, confidence.
- Cross-source organisation links of tier `fuzzy` never ship (MERGE_PLAN section 5: links across sources are not publishable until the precision audit clears the threshold). If the ledger carries link annotations, entries marked `fuzzy` (keys `link_tier`, `match_tier`, `org_link_tier`, `tier`) are stripped from link lists, and any observation or entity that still carries a fuzzy marker is dropped; the counts are in `COVERAGE.json` under `export`. The current ledger has no such annotations, so the counts are zero; the tests cover the case with fixtures.
- `PSEUDONYMOUS_DONOR` nodes keep only the register's pseudonym `individual:<12 hex>` and the flags `pseudonymous` and `donor_type`. A donor node whose label is not such a pseudonym is dropped, not shipped.
- From the badge sources (`parl_access_register`, `internet_archive`) only the sponsoring member (a PERSON in subject position of `SPONSORS_ACCESS_FOR`) may be a person; any other person node or observation from them is dropped (the ledger-integrity rule, enforced again at export). Pseudonymous PERSON nodes keep only the pseudonym.

## Accuracy audit

`st_release/accuracy.py` draws a seeded uniform sample (default 300, seed 20261201) of public-ledger observations, ordered by their content (not by their random ids or retrieval times, which change with every ledger build, so the same harvest data and seed always give the same sample), and re-checks each against the harvested file it cites: `document.uri` plus `document.source_record_id`, comparing labels, attributes and validity dates. The checkers read the harvest files directly and do not import the adapters. The cited file must still have the content hash recorded at ingest, else the observation is `unchecked`. It runs offline. The report gives matches, mismatches, missing records and an exact Clopper-Pearson lower bound (the helper in `st_release/stats.py`, shared with the org-match audit), and states what it cannot show: it tests ledger against harvest, not harvest against the live registers, and says nothing about missing records.

```
python -m st_release.accuracy --ledger build/ledger.json --n 300 --seed 20261201 --out /tmp/ACCURACY.md
```

The monthly refresh (`release/refresh.sh`, step 4) also checks every ledger record that has a checker, not a sample, and stops on any mismatch: `python -m st_release.accuracy --all --strict`. A sample of 300 rarely contains records of a small file (the access-badge register has under 200), so a checker or adapter fault confined to one file can pass the sample; the full run catches it. Comparison rules that are not plain equality: register dates in the Swiss form (01.09.2026) are read as calendar dates; a member named in a register by surname and first name matches the official name of the member it was linked to when every name part of the register entry is in it, accents aside; a consultation window whose end lies before its start is expected empty in the ledger.

## Download dates

`harvest/public/data/_retrieved.json` records, for every harvested file the ledger reads, the date it was downloaded and the evidence for that date. The adapters state it as the retrieval time of each observation (a file missing from the table stops the ledger build), and the datasheet shows it per source. The Parliamentary Services' terms of use require the download date to be visible. The monthly refresh updates the entry of every file it rewrites (`python -m st_release.retrieved --update`); `--check` lists adapter inputs without a date.

## Corrections

`docs/CORRECTIONS.md` is generated once from the retraction ledger and the merge corrections (`python -m st_release.corrections --write docs/CORRECTIONS.md`) and then edited by hand under "Corrections after this release"; regeneration keeps that section. The release refuses to build if a retraction id is missing.

## Tests

`PYTHONPATH=release:rules:measures pytest release/tests -q` (offline, tiny fixtures): allowlist and denylist enforcement, manifest checksums, accuracy sampling determinism, fuzzy-tier exclusion, pseudonym handling, refusal when rules fail, the tree is dirty, an envelope is invalid or a retraction is missing from the log.

### Test strength

A green suite only helps if it would turn red when the code is wrong. Three checks look after that:

- **Weakened tests.** `python release/st_release/test_guard.py --base <ref>` lists deleted test files, new
  skip/xfail/only markers, files that lose assertions and changed snapshots. CI runs it on every push and
  pull request (job `test-guard`, deliberately not a required check: red means a person must look), and
  `publish_public.sh` stops on it until the changes have been reviewed (`TESTS_REVIEWED=1`).
- **Mutation testing, by hand.** `python -m st_release.mutate <module> <tests…>` changes one operator or
  constant at a time and lists the changes the tests did not catch. Run it after changing the publication
  rules or the release guards, for example
  `python -m st_release.mutate rules/st_rules/person_metrics.py rules/tests/test_person_metrics.py`.
  A survivor is either a missing test or a change that cannot alter behaviour; decide which, and add a test
  for the first kind.
- **Duplication, by hand.** `npx jscpd@5.4.3 --min-lines 10 --min-tokens 80 --format python,javascript
  core adapters rules measures release site harvest/scripts` (ignore `node_modules`, `.venv`, `db`, `build`,
  `public` and data files). Logic that two producers share belongs in `harvest/scripts/lib/` or a shared
  Python package, so two published measures cannot drift apart.
- **Randomized inputs.** `site/tests/test_render_fuzz.py` feeds the Markdown renderer, the number
  localisation and the attribute escape thousands of generated strings (HTML, entities, quotes, control
  characters, link schemes, Markdown syntax) with fixed seeds, and checks that the output holds only the
  renderer's own tags, no event-handler attributes and only http(s) or mailto links. It runs with the site
  tests. Its first run found that a NUL character in source text crashed the renderer.

## Not done here

Nothing is uploaded or tagged. Publishing the bundle (hosting, DOI, signing) and the right-of-reply process for named organisations are separate decisions.

## Publishing to the public repository

The public repository (github.com/transparence-suisse/transparence-suisse) has its own history. Publish the
current HEAD with `release/publish_public.sh <public-clone> "message"`: it copies the tree only, scans it
with gitleaks and pushes to main, where CI runs and the Pages workflow rebuilds the site. Lead files,
raw caches and the unredacted ledger are not tracked, so they cannot be copied.

## Links of the published site

`.github/workflows/linkcheck.yml` runs `release/st_release/linkcheck.py` every week against the live site: it
crawls the site's own pages and requests every external link once. A 404, 410, a persistent server error or a host name that no
longer resolves fails the run; connections that get no answer (some cantonal sites refuse cloud machines) are
warnings; redirects are listed so the link can be updated; 401, 403 and 429
(bot checks) are listed as warnings, because a person with a browser gets through. Run it by hand with the
site's URL as the only argument.

## Backup of the local cache

`harvest/db` holds raw source pages, some of which cannot be fetched again (old register states, archived
snapshots). `release/backup_cache.sh <folder outside the repository>` writes a dated `.tar.gz` with a
`.sha256`, takes the SQLite database with SQLite's online backup, checks the archive's file list and the
database's integrity, and makes both files read-only. Run it after every refresh and keep a copy on a second
disk. The archive is private like the cache.

## Monthly data refresh

`release/refresh.sh` fetches every source again (`--no-fetch` re-derives from the data on disk), then runs, in
order and stopping at the first failure: the data-loss guard (`python -m st_release.refresh_guard`: a vanished
resource, a row count down by more than 5 % or a single-document file down by more than 20 % stops the run),
the lead snapshot and measures, the publication rules, all test suites, a commit of the data folders only,
and the release bundle and site with their tests. It never publishes: read the notes the guard printed, add
translations for new strings if the site tests ask for them (`site/i18n/extract.py`), then publish with
`release/publish_public.sh`. A stopped run leaves the working tree changed and nothing committed; undo it with
`git checkout -- harvest/public measures/st_measures/data`.

### When a refresh stops

The December 2026 refresh stopped eight times; each stop was a real finding. What was learned:

- **Resume, don't restart.** Fix the cause, commit the fix (code, tests or a reviewed list only), then run
  `release/refresh.sh --resume`: it keeps today's downloads and reruns from step 2. Restarting would download
  everything again and consume the alert state a second time.
- **Members, committees and mandates** come from the local parliament dump. Step 1 runs
  `harvest/scripts/build_local_data.mjs` before the harvest; without it these files silently stay at the
  previous dump. Their download date is the dump's `generated_at` (`FROM_META` in `st_release/retrieved.py`),
  not the day a later script patched them.
- **A schema stop** (a field the schema does not list) needs a decision, not a bypass: a public identifier of
  an organisation or a member's office (a Wikidata item, a register id) may be added to `schemas.json` with a
  description of where it comes from; anything that describes a private person (address, phone, email, a
  person's role outside office) is removed at the producer instead.
- **Contact data in leads or feeds** (a phone number, an email, "Frau …" as a host) is dropped by `orgOnly()` in
  `harvest/scripts/lib/alerts.mjs`; names next to a business number in consultation titles by `noPersons()`.
  If a site or rules test finds one, extend those filters and rebuild events from the committed state
  (`git checkout -- harvest/public/feeds`), never patch the output.
- **Alert and watch state** (`harvest/db/alerts`, `harvest/db/watch-state.json`) is consumed by each run. If a
  run had to be repeated, restore both from the newest cache backup before the next run, so changes are not
  reported twice or lost.
- **Per-organisation feeds** (`harvest/public/feeds/org-*.xml`) and `register_changes.json` stay local (gitignored,
  layer LEAD); only the national feeds ship.
- **Tests that pin a count** from an earlier month fail on every refresh. Write them against the data file
  (the count a file states, or a range) and note the month's value in a comment. Hand-written counts in
  `harvest/README.md` are updated in the same commit as the data (step 6 adds that file).
- **Source format changes:** the federal procurement list switched to Excel serial dates in 2025; the
  reader (`cellDate` in `harvest/scripts/lib/xlsx.mjs`) takes both. When a year suddenly has no dates or a new
  "no year" group appears, check the raw cells before writing it up.
- **New public-law organisations with mandates** must be classified in
  `measures/st_measures/data/soe_candidates.json` (the test lists them all at once if you run it alone); use the
  existing reasons, and `unresolved` with "Nicht recherchiert" when ownership is not documented.
- **Translations:** most new strings are earlier sentences with new numbers. Reuse the earlier translation and
  check thousands separators and decimal commas by hand; translate only sentences whose wording changed.
