# SwissLobby

**Swiss Institutional Transparency & Structural Network Analysis System.**

A reproducible, source-backed knowledge graph of institutional relationships between
Swiss politics, business, finance, lobbying, and public institutions — built only from
legally obtained public or properly licensed data.

## Core principle (non-negotiable)

This is a **structural transparency tool**, not a corruption detector, accusation engine,
or moral-judgment system. Every output is evidence-based, fully explainable, reproducible,
source-backed, and politically neutral. The system never infers wrongdoing, intent, or
morality. See [docs/architecture/overview.md](docs/architecture/overview.md) and
[docs/adr/0002-neutrality-and-fact-vs-derived.md](docs/adr/0002-neutrality-and-fact-vs-derived.md).

## Architecture at a glance

Two tiers keep **fact** and **derived structure** strictly separated:

- **Tier 1 — Observation ledger (Postgres, append-only).** Every fact *as extracted from a
  source*, immutable, with full provenance. This is the evidence of record.
- **Tier 2 — Canonical graph (Neo4j).** A deterministic, re-runnable function of Tier 1 +
  versioned reconciliation rules. Entities resolved, claims reconciled, every edge carrying
  confidence, bitemporal validity, and back-references to the observations supporting it.

Because Tier 2 is reproducible from immutable Tier 1, the whole graph is **audit-safe**:
re-run reconciliation and you get the identical graph (a deterministic `graph_digest`).

## What it shows

- **Profiles** for every entity — type-specific facts (profession, canton, tenure, sector,
  commercial-register UID…), an openly-licensed portrait, and every tie expandable to its
  **source record**.
- **Interlocks** — organisations bridging parliamentarians across parties, with a cross-party
  *lift* measured against a null model.
- **Co-sponsorship** and **roll-call voting** networks — who writes and votes together.
- **Legislative activity** with a mandate↔topic **alignment** cross-check (structural overlap
  only, never an implication of influence).
- **Seniority**, **demographics** ("who governs"), and a filterable/sortable **Directory**.

## Repository layout

```
apps/api            FastAPI backend (read-only views + click-through provenance)
services/ingestion  Source connectors (Parliament, Zefix, Lobbywatch, simap, SOGC)
services/resolution Splink-based probabilistic entity resolution
services/reconciliation  Observations → canonical Neo4j graph
services/analytics  GDS structural metrics (centrality, interlocking directorates, …)
packages/schema     Node/predicate vocabulary + pydantic models (shared contract)
packages/provenance Evidence, confidence, bitemporal validity model
infra/              docker-compose, Neo4j/Postgres config, CI
data/fixtures       Test fixtures (small, real-shaped source samples)
docs/               Architecture + ADRs
```

## Quick start (dev)

The dev stack needs no infrastructure — the API self-bootstraps the workspace and serves a
real-data snapshot if present (else fixtures):

```bash
.venv/bin/python apps/api/serve.py          # FastAPI on :8000
```

Full Postgres/Neo4j wiring (for production-scale storage) is optional:

```bash
cp .env.example .env && docker compose -f infra/docker-compose.yml up -d && uv sync
```

Develop: `.venv/bin/python -m pytest packages services apps -q` · `ruff check .` ·

## Refresh the data (offline, reproducible)

Large snapshots are git-ignored and rebuilt by scripts; the compact public outputs are
committed JSON artifacts. The site footer surfaces each side-car's freshness independently.

```bash
# Canonical-graph snapshot. Flags are additive; everything below is optional.
.venv/bin/python scripts/ingest_live.py                  # current parliament only
.venv/bin/python scripts/ingest_live.py --votes 30       # + the 30 most recent roll-call votes
.venv/bin/python scripts/ingest_live.py --history 400    # + bounded historical mandates
.venv/bin/python scripts/ingest_live.py --er-eval        # also print ER calibration metrics

# Optional: precompute centrality so the API serves /api/centrality instantly on first load.
.venv/bin/python scripts/precompute_centrality.py

# Sidecars (each one independently mtime-tracked by the API; refresh on its own cadence).
.venv/bin/python scripts/fetch_zefix_uids.py   # LINDAS commercial-register UIDs
.venv/bin/python scripts/fetch_photos.py       # Wikimedia Commons portraits
.venv/bin/python scripts/fetch_business.py     # legislative business (aggregate by sector and type)
.venv/bin/python scripts/fetch_votes.py        # roll-call voting similarity (side-car form)
```

> Folding votes into the snapshot (`--votes N`) is what makes `/api/correlation` (voting
> similarity ↔ shared affiliation, party-controlled) operate on real data instead of returning
> "no pairs". Without it, the `/api/voting` side-car still works as a lightweight at-a-glance view.

## Data sources & credit

All data is official open government data, accessed via official endpoints and credited per
fact. With thanks to:

- **Swiss Parliament** — [ws.parlament.ch OData](https://ws.parlament.ch/odata.svc): members,
  committees, interest declarations, occupations, business, votes.
- **LINDAS / Zefix** — federal [Linked Data Service](https://lindas.admin.ch) commercial register
  (organisation UIDs).
- **Wikidata / Wikimedia Commons** — openly-licensed (CC) portraits; each links to its source
  page for author + licence.

See [docs/architecture/data-sources.md](docs/architecture/data-sources.md) for the full source
registry, licensing, and known coverage gaps.

## Retired: the web interface

The earlier Next.js reader interface (`apps/web`) is retired and not part of this repository. The published
site is the static site in `site/` at the repository root; `apps/api` remains for local analysis only.
