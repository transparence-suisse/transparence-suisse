# SHAB / SOGC historical Handelsregister data: research findings

Research date: 2026-12-01. Scope: web sources only. No accounts were created and no forms were submitted. Two unauthenticated GETs were attempted, both listed below.

Verification labels:
- **[OFFICIAL]**: read from a Swiss federal publication or federal site.
- **[SECONDARY]**: third-party vendor or community source, not verified against an official document.
- **[UNVERIFIED]**: stated in a search summary or inferred; not confirmed in a source I could read.

## Short answer

1. **No official public API documentation for SHAB was found.** The only API reference I found is a third-party vendor description [SECONDARY]. The base path `https://www.shab.ch/api/v1/publications` returned HTTP 401 to an unauthenticated GET, so it is not open for anonymous use [OFFICIAL-ish: observed response].
2. **The official federal information sheet describes the publication layers as follows** [OFFICIAL]:
   - HTML publications are searchable from 3 September 2018 on the SOGC homepage, with an archive search covering 1999 to 2 September 2018.
   - Some HTML publications are displayed only for a limited period, "to protect personal data and for other reasons".
   - Individual PDF issues from No. 1 of 3 January 2002 onward can be downloaded by date. Full-text search needs the issue downloaded first, and the portal does not search across PDF issues.
   - Digitised SOGC issues from 1883 are full-text searchable on E-Periodica (1883 to 2020) and accessible per issue on e-Helvetica.
3. **This matches the observed "rolling fortnight" behaviour.** Nothing official says the machine interface returns arbitrary past date ranges. The displayed layer is time-limited, and the historical record sits in PDF archives and the National Library collections.
4. **Zefix is search-only.** The Federal Office of Justice says it is not possible to obtain the whole database or parts of it, and there is no bulk download [OFFICIAL]. Zefix does have a REST API with Swagger documentation, but I could not read the endpoint list.

## 1. Endpoints, parameters, pagination, rate limits, auth

| Item | Finding | Label | Source |
|---|---|---|---|
| `GET https://www.shab.ch/api/v1/publications` (no credentials) | HTTP 401 Unauthorized | [OFFICIAL-ish: observed] | https://www.shab.ch/api/v1/publications (fetched 2026-12-01) |
| Date, rubric, canton, UID query parameters for SHAB API | Not found in any official source. A vendor describes `searchPeriod` (TODAY, LAST7DAYS, LAST30DAYS, CUSTOM), `startDate`/`endDate` (YYYY-MM-DD, inclusive), `rubrics` (e.g. HR), `subRubrics` (e.g. HR01), `publicationStates`, `language`, `tenants` (federal vs cantonal gazette). Canton and UID are described as output fields only. | [SECONDARY] | https://apify.com/actor-x/shab-actor |
| Pagination | Vendor says `pageSize` is capped at 100 and that a single date-windowed query is capped at 3,000 results. | [SECONDARY] | https://apify.com/actor-x/shab-actor |
| Per-publication XML | Vendor describes `/api/v1/publications/<id>/xml`. The official info sheet says several publications can be obtained together as PDF, Word or XML. | [SECONDARY] for the path; [OFFICIAL] for the bulk XML/PDF option | https://apify.com/antndev/swiss-shab-amtsblatt-monitor.md (search result), https://www.nb.admin.ch/dam/en/sd-web/Idy-UNQ4fWWs/shab-info_e(2026).pdf |
| Rate limits | Not found. | [UNVERIFIED] | none |
| Auth | Anonymous GET returns 401. The vendor also describes an "official API", without details. | [OFFICIAL-ish: observed] | https://www.shab.ch/api/v1/publications |
| amtsblattportal.ch | Homepage text retrieved was only "eSHAB" and "Loading..." (JavaScript shell). No API or terms link was visible. | n/a | https://www.amtsblattportal.ch |

Note on the vendor's 13 excluded cantonal gazettes: the vendor says 13 external cantonal gazettes (including AG, GE, VD) are "not accessible via this API" [SECONDARY]: https://apify.com/actor-x/shab-actor

## 2. Historical depth and archive access

Official, from the National Library and SECO information sheet "Search for company information in the Swiss Official Gazette of Commerce SOGC" (last updated 20.3.2026) [OFFICIAL]: https://www.nb.admin.ch/dam/en/sd-web/Idy-UNQ4fWWs/shab-info_e(2026).pdf

- **HTML layer:** simple keyword search on the homepage for HTML publications since 3 September 2018. Advanced search (period, category) under the Publications tab. Archive search covers HTML publications issued 1999 to 2 September 2018.
- **Limited display:** "certain SOGC publications in HTML format are only available for a limited period", to protect personal data. Such publications remain in the PDF archive.
- **PDF archive:** individual issues from No. 1 of 3 January 2002 onward, downloadable by publication date. No cross-issue search.
- **E-Periodica:** SOGC from 1883, full-text search covering 1883 to 2020. Sogc.ch 2002 to 2020 is also listed there.
- **e-Helvetica:** SOGC No. 1, 4.1.1883 to No. 114, 15.6.2001, and Sogc.ch No. 115, 18.6.2001 to No. 37, 22.2.2018. Issues can be addressed by exact date (example in the sheet: Unit 8, 1, 03.01.1890). The sheet's e-Helvetica and E-Periodica ranges differ, so verify before relying on them.
- **Machine-readable?** E-Periodica and e-Helvetica are digitised with OCR according to a National Library search summary [UNVERIFIED for OCR detail]. Whether bulk machine access exists for them was not confirmed.

Search-summary claim, not confirmed in the sheet: "the online archive search period is limited to a maximum of three years" [UNVERIFIED]. The sheet text I read does not state this limit.

## 3. Terms of use, licence, personal data

- **Legal validity:** only the individually signed PDF publication is legally binding. The HTML and XML forms are not [OFFICIAL]: https://www.nb.admin.ch/dam/en/sd-web/Idy-UNQ4fWWs/shab-info_e(2026).pdf
- **Licence / reuse terms for SHAB data:** not found. The amtsblattportal.ch homepage did not render its terms. The SECO page returned HTTP 404 [OFFICIAL-ish: observed]. The Federal Statistical Office general terms exist but are not SHAB terms [OFFICIAL, not applicable]: https://www.bfs.admin.ch/bfs/en/home/bfs/bundesamt-statistik/nutzungsbedingungen.html
- **Zefix reuse terms:** none stated on the BJ page [OFFICIAL]: https://www.bj.admin.ch/de/handelsregister-zefix-und-regix
- **Personal data:** the sheet confirms that some HTML publications are withdrawn after a period for data protection reasons [OFFICIAL]. The exact retention period is not stated.
- **Personal data fields in publications:** see section 5. The vendor says debtor name, place of origin and address appear in its output [SECONDARY].

## 4. Alternatives for historical HR mutation data

### Zefix (REST API and web)

- **Scope:** Zefix is the federal company index, updated daily. It offers individual searches with filters, no subscriptions, and no bulk download. Quote from BJ: "Es ist auch nicht möglich, die gesamte Datenbank oder Teile davon zu beziehen." [OFFICIAL] https://www.bj.admin.ch/de/handelsregister-zefix-und-regix
- **Central Business Name Index:** covers all active partnerships and sole proprietorships registered in the SOGC, plus those deleted since 1 January 2000 [OFFICIAL]: https://www.nb.admin.ch/dam/en/sd-web/Idy-UNQ4fWWs/shab-info_e(2026).pdf. This applies only to these two legal forms, as far as the text says.
- **REST API:** exists, with Swagger documentation at https://www.zefix.admin.ch/ZefixPublicREST/swagger-ui/index.html [OFFICIAL link]. The page rendered only a shell, so no endpoint list was verified. Base URLs seen in a community wrapper: `https://www.zefix.admin.ch/ZefixPublicREST/api/v1` (prod) and `https://www.zefixintg.admin.ch/ZefixPublicREST/api/v1` (test) [SECONDARY]: https://github.com/validitylabs/zefix. The wrapper uses `USR`/`PWD` variables, which suggests username/password credentials [SECONDARY].
- **Access:** no self-service sign-up on the BJ page. Contact zefix@bj.admin.ch to request API access [OFFICIAL]. A vendor says credentials are requested by email [SECONDARY].
- **Historical mutations via API:** not confirmed. The BJ page does not say whether UIDs, historical entries or changes are exposed [OFFICIAL, silent]. Treat historical mutation access as unknown until the Swagger file is read.

### Open data

- opendata.swiss hosts a Zefix dataset with SPARQL examples. Its subset covers current core data for active entities only: name, seat, domicile address [OFFICIAL, via BJ page: https://www.bj.admin.ch/de/handelsregister-zefix-und-regix]. The opendata.swiss query page returned HTTP 403, so the dataset's licence and time coverage are unverified.
- LINDAS (lindas.admin.ch) SPARQL: not checked in this session. Status unknown.

### Cantonal registry offices

- Each cantonal commercial register office has contact details reachable from the registered-office field in the SOGC [OFFICIAL, sheet]. Cantonal gazettes such as AG, GE, VD sit outside the SHAB API per vendor [SECONDARY]. Cantonal offices are the fallback for their own mutations, but their bulk access policies were not checked.

## 5. What a publication contains

Verified only in vendor output fields. No official XML data model was read: the BJ XML data model PDF returned HTTP 404 at the URL tried.

| Field | Present? | Label | Source |
|---|---|---|---|
| Person name | Yes (debtorName, "enriched") | [SECONDARY] | https://apify.com/actor-x/shab-actor |
| Heimatort ("von X") | Yes, as place of origin (debtorPlaceOfOrigin), "if applicable" | [SECONDARY] | same |
| Wohnort ("in Y") | Yes, as primary address (debtorAddress) | [SECONDARY] | same |
| Role / function | Not described in vendor output | [UNVERIFIED] | same |
| Signing authority (Zeichnungsberechtigung) | Not described | [UNVERIFIED] | same |
| Birth date / year | Not described | [UNVERIFIED] | same |

Recommendation for personal data: treat every field above as personal data under Swiss data-protection law. Confirm against the official XML data model before storing anything. The Federal Data Protection Act (revFADP) applies to personal data processing. This is general knowledge and was not verified in a source in this session [UNVERIFIED].

## 6. Recommendation: building a historical HR-mutation dataset (2016 to today)

Priority order, with the legal and practical reasons:

1. **Ask the operators in writing first.** Send questions to the Federal Office of Justice (zefix@bj.admin.ch) about Zefix API access, historical and mutation data, and reuse terms. Ask the National Library or the SHAB editorial office about machine access to the e-Helvetica/E-Periodica and PDF archives. Get the answers in writing before bulk collection.
2. **Use the official PDF archive for 2016 to 2020 (and before).** For 2016 to 2 September 2018 the HTML archive is searchable on shab.ch; the PDF archive covers 2002 onward by issue date. Use the e-Helvetica per-date units (sheet example) for 2016 to 22 February 2018 where they are available. Download by issue date, store the raw signed PDFs, and parse the Handelsregister rubric (HR). Rate-limit requests and log them.
3. **Use the SHAB machine interface only for the window it exposes.** The rolling window returned by the API should be treated as current data. Do not rely on it for history. Verify the XML/PDF bulk options directly with the operator.
4. **Use Zefix for master data and UID linkage**, not for mutation history, unless the Swagger file confirms a changes endpoint. Keep the UID as the join key.
5. **Keep only necessary personal data.** Name, UID and rubric are likely enough for a mutation dataset. Store Heimatort, residence and birth date only if a documented purpose requires them, and set a retention period.
6. **Do not rely on third-party scrapers** (e.g. Apify actors) as the data source. They are unverified, may violate terms, and create a provenance problem. Use them only as a cross-check.
7. **Record provenance for each row:** source (SHAB PDF or e-Helvetica unit), publication date, issue number, and retrieval date.

Open items to close before building: (a) read the Zefix Swagger spec for endpoints and rate limits; (b) read the official SHAB/amtsblattportal terms page; (c) obtain the official XML data model; (d) confirm the 2002 to 2018 e-Helvetica and E-Periodica ranges, because the sheet lists two different boundaries.

## Sources (all URLs read or attempted in this session)

- https://www.nb.admin.ch/dam/en/sd-web/Idy-UNQ4fWWs/shab-info_e(2026).pdf (OFFICIAL, read via text extraction, last updated 20.3.2026)
- https://www.bj.admin.ch/de/handelsregister-zefix-und-regix (OFFICIAL, Zefix/REGIX page)
- https://www.zefix.admin.ch/ZefixPublicREST/swagger-ui/index.html (OFFICIAL link; render returned only a shell)
- https://www.shab.ch/api/v1/publications (GET, HTTP 401)
- https://www.amtsblattportal.ch (JavaScript shell only)
- https://apify.com/actor-x/shab-actor (SECONDARY, vendor)
- https://apify.com/antndev/swiss-shab-amtsblatt-monitor.md (SECONDARY, search result)
- https://github.com/validitylabs/zefix (SECONDARY, community wrapper)
- https://www.bfs.admin.ch/bfs/en/home/bfs/bundesamt-statistik/nutzungsbedingungen.html (OFFICIAL, general terms, not SHAB terms)

Not retrievable (HTTP error): https://seco.admin.ch/... SOGC page (404); https://www.bj.admin.ch/bj/de/home/wirtschaft/handelsregister.html (404); https://www.bj.admin.ch/dam/bj/en/.../xml-data-model-e.pdf (404); https://www.opendata.swiss/... query (403).
