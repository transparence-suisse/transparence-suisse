# Data Source Registry

Authoritative public sources, their access methods, licensing, and **known coverage gaps**.
Coverage gaps are first-class: the system must never present incomplete self-declared data as
exhaustive. Last verified: 2026-05-27.

## Source quality hierarchy

Reliability comes from *reconciling* sources, not trusting one. Roughly, from most to least
authoritative per domain:

| Domain | Primary (authoritative) | Cross-validation / enrichment |
|---|---|---|
| Political mandates & interest ties | Parliament OData `PersonInterest` (self-declared) | Lobbywatch (human-curated) |
| Company existence & core data | Zefix REST (`UID` anchor) | LINDAS linked data |
| Directorships / officers | SOGC/SHAB gazette + cantonal HR extracts | Zefix, Lobbywatch |
| Committee membership | Parliament OData `MemberCommittee` | — |
| Voting | Parliament OData `Voting` / `Vote` | OpenParlData |
| Procurement | simap.ch / opendata.swiss | — |

## 1. Swiss Parliament — OData web service

- **Base URL:** `https://ws.parlament.ch/odata.svc/`
- **Format:** OData v3 (XML/Atom + JSON), `$filter`/`$select`/`$top`/`$skip`, `Language` param (DE/FR/IT/EN).
- **Key entities:** `Person`, `PersonInterest` (Interessenbindungen), `PersonOccupation`,
  `MemberCommittee`, `Committee`, `ParlGroup`, `Party`, `MemberParty`, `MemberCouncil`,
  `Vote`, `Voting`, `Business`, `Session`, `Canton`.
- **Anchor ID:** `PersonNumber` — stable identifier for parliamentarians.
- **Access:** public, no auth. Be polite (rate-limit).
- **Known issues:** large `Voting` / `Transcript` queries error server-side → must be paged in
  small batches. Reference wrappers: `swissparlpy` (Python), `swissparl` (R).
- **Coverage gap:** `PersonInterest` is **self-declared** by MPs — structurally incomplete and
  must always be labelled as such. Absence of a tie is *not* evidence the tie doesn't exist.
- **Licensing:** open government data; attribution required.

## 2. Zefix — Central Business Name Index (commercial register)

- **Base URL:** `https://www.zefix.ch/ZefixPublicREST/api/v1` (Swagger-documented).
- **Format:** JSON REST.
- **Operations:** company search (by name/UID), company detail by UID, SHAB/SOGC publication refs.
- **Anchor ID:** `UID` (CHE-###.###.###) — universal company identifier. This is the strongest
  anchor in the whole system.
- **Access:** free; credentials granted on request by the Federal Office of the Commercial Register.
- **Coverage gap:** the public index gives company *core* data (name, UID, legal form, address,
  purpose, status, publication refs) but **not** a complete officers/board list. Directorship
  (person↔company) edges must be derived from SOGC/SHAB publications and cantonal HR extracts.
- **Also available as:** Linked Data / SPARQL via LINDAS (`register.ld.admin.ch`).
- **Licensing:** open government data; attribution required.

## 3. SOGC / SHAB — Swiss Official Gazette of Commerce

- **What:** daily publications of commercial-register mutations (new appointments, resignations,
  signatory changes). This is the **primary source for directorship edges with dates**.
- **Access:** `shab.ch` publication feed; structured XML for recent mutations.
- **Coverage gap / difficulty:** free-text person names → hardest entity-resolution case
  (no person ID). Routed through the full Splink pipeline + human review queue.

## 4. Lobbywatch.ch

- **What:** ~50,000 human-verified records since 2014 on parliamentarians' interest ties, mandates,
  and organizations. Journalistic standard; authorized before publication.
- **Access:** open-source database, SQL export + JSON interface.
- **Role:** highest *semantic* quality, but a **secondary/derived** source. Used to cross-validate
  and gap-fill Tier-1 observations from Parliament/Zefix — never as sole ground truth.
- **Licensing:** open; verify attribution/share-alike terms per export.

## 5. simap.ch — public procurement

- **What:** federal/cantonal/communal tenders and awarded contracts.
- **Access:** simap platform (API integration exists) + procurement datasets on opendata.swiss
  and research mirrors (Uni Bern, digitale-nachhaltigkeit).
- **Role:** authoritative for `RECEIVED_CONTRACT` edges (agency → company).
- **Coverage gap:** federated across three government levels; structure and completeness vary.

## 6. opendata.swiss

- **What:** central CKAN catalog (Solr/Lucene search API), run by the Federal Statistical Office.
- **Role:** discovery + hosting for many of the above datasets; standard open-use licenses
  (mostly "open use, attribution required").

## Legal basis (revised FADP / nDSG, in force 2023-09-01)

- Processing data the subject made **publicly accessible** without use restriction is generally
  permissible; public-figure data relating to their **public activity** is favored.
- Private controllers need no per-processing legal basis but require justification for any
  personality-right infringement (overriding interest / legal duty / consent — Art. 31).
- Art. 27 provides a media/journalism exemption.
- **Design implications:** data minimization (only public-activity-relevant attributes), full
  provenance and transparency, right-to-information support, and an audit trail — all of which the
  two-tier model already provides. Private-life data is out of scope by construction.
