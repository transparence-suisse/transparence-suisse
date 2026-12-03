# swiss_lobbyrinth: v1 vs v2 inventory

Scope: read-only comparison of the two project folders under
`<EVAL_DIR>/`. Nothing in those folders was modified.
Large data files (SQLite DB, CSV.gz, multi-MB JSON) were listed, not read.

---

## 1. What v1 is

**Path:** `<LOBBYRINTH_V1_CHECKOUT>`

- **Stack:** Bolt.new scaffold (`.bolt/`), Vite 5 + React 18 + TypeScript SPA, Tailwind 3, lucide-react, Supabase (`@supabase/supabase-js`) with Postgres tables, SQL views, and two Deno edge functions. No tests, no CI, no router (view switching via `activeView` state).
- **Purpose as stated:** a "Swiss political transparency" dashboard: politicians, paid board mandates, committees, votes, conflict flags, influence rankings, risk scores, co-voting network.
- **What the data actually is:** synthetic. 74 `random()` calls across the seed migrations assign invented politicians (for example "Anna Müller") to real companies (UBS, Nestle, Roche) with fake `source` strings such as 'Swiss Federal Elections Database'. The UI labels this as "Official Swiss Parliament" (`src/App.tsx:344`) and "Data retrieved from Swiss Parliament transparency database" (`src/App.tsx:89`).
- **Only real-data code:** `scripts/fetch_parliament_data.js` (fetches councillors, committees, parties from the old endpoint `ws-old.parlament.ch` over cleartext HTTP and only logs them) and `supabase/functions/import-parliament-data` (which never writes to the DB and returns `slice(0, 10)` "for testing").
- **Internal status:** `ANALYSIS.md` (a review dated 2026-06-03) finds about 48% of `src` is orphaned dead code, `tsc` reports 26 errors, and there is a crash at `src/App.tsx:986` (`data.politican`). `REMEDIATION_PROMPT.md` is an untracked fix brief. A fix commit (`acfdb6a`) corrected the typo.
- **Date of last change:** git last commit 2026-06-03 01:07 (+0200), `acfdb6a` "Fix crash on politician profile". The repo has only 2 commits (`f7d4d6b` baseline snapshot, `acfdb6a` fix). Note: `ANALYSIS.md` says no git history existed; that was true of the zip it reviewed, but the folder now has `.git`.
- **Size:** `src` has 28 files; `dist/` and `node_modules/` are present (not inspected).

**v2 for comparison:** `<LOBBYRINTH_V2_CHECKOUT>`
- Git repo, 123 commits, checked out on branch `redesign/evidence-layer` (branches also: `main`, `improve/v2`). Last commit 2026-09-10 03:33 (+0200), `b88ef29`.
- A different project in form and substance: a Node.js (ESM) data pipeline plus a statically baked evidence site. No React, no Supabase, no `src/`.

---

## 2. Only in v1 (not in v2)

### Product and UI
- **Interactive React SPA.** 14 inline views and 5 imported views in `App.tsx` (2,138 lines), with a sidebar and modal. v2 is a static, zero-JS site (ADR-0004, ADR-0006), so client-side interactivity is v1-only.
- **Views with no v2 counterpart:**
  - Politicians list and PoliticianProfile (v2 has `public/mps.html`, which is static)
  - Influence Rankings (`politician_influence`) and Conflict Detector (`politician_risk_scores`). v2 deliberately rejects per-person scores (ADR-0008: "never scored").
  - Monitoring Alerts (see the tables below)
  - Network Analysis and Network Graph (`NetworkGraph.tsx`, co-voting network)
  - Policy Timeline and Career Timeline
  - Sector Analysis and Sector chart (`SectorChart.tsx`; v2 has only `retired/sectors.json`)
  - Voting Records
  - Political Parties (v2 has `retired/political_parties.json`)
  - Search
- **Dead code in v1 (never rendered):** NetworkView, OrganizationProfile, PoliticianProfile, SearchView, SectorAnalysis, VotingRecords, Politicians, Dashboard, CareerTimeline (imported only), and components Badge, FilterSort, NetworkGraph, ProvenancePanel, SectorChart, Sidebar. Estimated at about 48% of `src` lines by `ANALYSIS.md`.

### Data model (Supabase migrations, 21 files, 2026-05-27 to 2026-06-01)
Tables and views created in v1 that v2 has no equivalent for, by name:
- `alerts`, `alert_subscriptions`, `activity_log`: monitoring and alert model. v2 has `scripts/watch.mjs` and `db/watch-state.json`, which is only a partial match.
- `legislative_outcome_predictions`, `party_alignment_models`, `politician_voting_predictions`, `politician_cluster_membership`, `voting_pattern_clusters`, `voting_anomalies`: predictive and clustering layer. All seeded with `random()`. Not carried into v2; v2 ADR-0007 moved away from vote-based analysis.
- `politician_influence` and `politician_risk_scores` views: per-person scoring. v2 rejects this (ADR-0008, ADR-0012, ADR-0014).
- `career_milestones`, `relationships`, `companies`, `interests` (a v1-specific shape; v2 uses `person_interest.json`, `mandates.json`, `person_committee_history.json`, `person_party_history.json`).
- `lobbying_meetings`: no direct v2 equivalent found in the file list.
- `entities`, `entity_aliases`, `data_sources`: an explicit provenance and entity-alias model. v2 covers naming and provenance in `docs/METHODOLOGY.md` ("Matching organisation names") and in source-linked JSON, but not with these table names.
- `voting_pattern_clusters` and `vote_records` (v2 has `public/data/parliamentary_votes.json` and an all-votes CSV.gz archive, retained as infrastructure per ADR-0007).

### Backend and tooling
- Two Deno edge functions: `export-data` (CSV/JSON dump using the service-role key, `Access-Control-Allow-Origin: *`, no auth check) and `import-parliament-data` (broken scraper). Neither exists in v2.
- Supabase RLS policies that allow any authenticated user to insert or update any row (for example "Authenticated users can insert politicians"). Not a feature to keep.
- `.bolt/prompt` design brief (asks for non-cookie-cutter, production-grade UI). Taste guidance only.
- `REMEDIATION_PROMPT.md` and `ANALYSIS.md`: review artifacts for v1 only.

---

## 3. Only in v2 (brief)

- **Data pipeline:** about 70 scripts in `scripts/` (fetch_* and build_*), plus `lib/`, `data/`, and `build_all.mjs` (dependency-ordered; `npm run build:plan` prints the order). Sources include parlament.ch, Fedlex (consultations, law XML, Botschaften), Lobbywatch, EFK political finance, SHAB, procurement, cantonal registers, Wikidata, and the Art. 69 building-pass register.
- **Database:** `db/` holds a 3.3 GB `swisslobby.sqlite` (plus `-wal` and `-shm`), 2 large JSON files (`rapporteurs.json` 15 MB, `subject_business.json` 7 MB), and `consultation-pdfs/`, `finance-forms/`, `law-xml/`, `submissions/`, `acts/` (35 files) and several snapshot folders.
- **Public site:** 11 static HTML pages (index, einfluss, kommission, gruppen, geld, pruefstand, langzeit, spuren, findings, mps, feed) plus `public/befund/` and `public/data/` (about 60 JSON/CSV outputs, `datapackage.json` Frictionless descriptor).
- **Documentation:** `docs/` with METHODOLOGY, LANDSCAPE, COMPOSITION, LONGITUDINAL, and 14 ADRs in `docs/decisions/`. Also `Bericht-Lobbying.pdf` (about 4 MB) and MIT (code) / CC-BY-SA (data) licences.
- **Quality and governance:** `scripts/findings.test.mjs` (vitest, `npm test`), CI workflow `.github/workflows/ci.yml`, a weekly `observatory.yml` cron that refreshes data, and GitHub issue templates for corrections, data errors, and leads.
- **Ops:** `grind.log`, `watch-state.json`, `.nvmrc` (18.18).
- **Method:** the "two systems" boundary (ADR-0011: records vs leads), null models, Bonferroni correction, and a published scoreboard (`pruefstand.html`, eleven of fifteen known cases).
- **Retired outputs:** `retired/` holds 10 JSON files from earlier analyses.

---

## 4. Worth carrying into a merged tool

1. **Interactive components (v1 to v2).** `NetworkGraph.tsx`, `FilterSort.tsx`, and `SectorChart.tsx` could be ported as progressive enhancements on top of v2's static pages (ADR-0006). Their data layer must be rewired to v2's JSON outputs. Do not port the synthetic seeds.
2. **Monitoring and alert model.** The `alerts` / `alert_subscriptions` / `activity_log` schema (`supabase/migrations/20260601232907_add_monitoring_alert_system.sql`) is a usable spec for turning v2's `watch.mjs` change detection into subscribable alerts.
3. **Provenance panel concept.** `ProvenancePanel.tsx` shows a per-claim source and a "does not imply wrongdoing" disclaimer (v1 line 106, currently dead code). v2 already carries that message in METHODOLOGY, so the UI pattern may still be worth reusing per finding.
4. **Entity and alias tables.** The `entities` / `entity_aliases` / `data_sources` design is a clean reference for v2's name-matching layer. Compare it with v2's current matcher before adopting anything.
5. **Procurement and campaign-finance schema shapes.** v1's `procurement_contracts` and `campaign_contributions` tables are reference shapes. v2 already has real fetchers, so use them only as a field checklist.
6. **Export hygiene checklist from v1 review.** The v1 `ANALYSIS.md` findings (CSV formula-injection risk, service-role key exposed in a public function, cleartext HTTP fetch) are useful as a checklist. Confirm v2's export scripts handle formula characters, since this was not checked here.
7. **Do not carry over:** per-person influence and risk scores, predictive and clustering models seeded with `random()`, `politician_voting_predictions`, and the Supabase RLS write policies. v2 has already rejected these for good reasons (ADR-0007, ADR-0008).

---

## 5. Other contents of the eval folder

Directly inside `<EVAL_DIR>/`, besides the two project folders:
- `.DS_Store` (macOS metadata, 6 KB)
- `.claude/` containing one file, `launch.json`. It defines a dev server named "swiss-lobbyrinth" that runs `npm --prefix swiss_lobbyrinth-v2 run dev` on port 5173. In v2 that script is `python3 -m http.server 5173 --directory public`, so it serves the static site.

No other files or folders are present.
