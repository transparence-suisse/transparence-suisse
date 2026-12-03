# Entity resolution on the merged ledger: report

Input: `build/ledger.json` from `python -m st_adapters.cli` (45,341 entity observations, 129,933 observations, 10 source ids from 15 adapters).
Reproduce: `python core/scripts/resolve_merged.py --mode both` (about 2 minutes per mode, no network). Numbers below come from `build/resolution/{baseline,improved}.json`; "before" is the resolver at commit `dab73be` run unchanged (`build/resolution_orig/baseline.json`).

Role vocabulary used for cross-source counts (derived from source + predicate, see `org_roles` in the script):
`procurement_supplier` (bkb_procurement entities), `efk_donor` (efk CONTRIBUTED_TO subject), `consultation_respondent` / `consultation_invitee` (fedlex RESPONDED_TO / INVITED_TO subject), `interest_register` (any org in parliament_odata, lobbywatch, cantonal registers, badge/access registers, group secretariats).

## 1. Baseline (before)

| | |
|---|---|
| PERSON mentions (distinct keys) | 3,733: 3,045 anchored to `parliament/PersonNumber`, 688 label-only |
| PersonNumbers that carry a real name | 259 of 3,045 (the other 2,786 are bare numbers from the committee/faction history, no name anywhere) |
| Organisation-type mentions | 24,364 (ORGANIZATION 12.4k, COMPANY 10.0k, ASSOCIATION 1.0k, AGENCY 531, FOUNDATION 352) |
| Org mentions anchored to a Zefix UID | 0 (no UID index in the pipeline; `core/data/zefix_uids.json` holds 71 UIDs) |
| Org clusters | 23,339; size 1: 22,329, size 2: 995, size 3-5: 15; largest = 3 mentions |
| Clusters with 2+ roles | 906 |
| Review queue (FS band 0.50-0.95) | 16,986 pairs, never consumed by anything |

Top-20 "ambiguous" clusters in the baseline are not informative: no cluster exceeds 3 mentions, because the shipped resolver only merges identical normalised names and Jaro-Winkler >= 0.97 pairs. The ambiguity sits in the 16,986 queued pairs and in the 22,329 singletons that are variants of one body ("Fédération romande des consommateurs (FRC)" and eleven spellings of it stay separate).

## 2. What changed

* `sl_resolution/orgmatch.py`: Python port of `harvest/scripts/lib/orgmatch.mjs` (`same_body`), tightened (section 4).
* `text.normalize_org`: DE/FR/IT legal forms (AG, Aktiengesellschaft, SA, S.A., société anonyme, società anonima, GmbH, Sàrl, S.à r.l., Sagl, ...), postal-address tails (postcode, street, bare place), `c/o` hosts; scope segments like ", Sektion Basel" are kept.
* `EntityResolver(body_match=True)`: new stage after exact-name unification. Candidates share a distinctive token carried by at most 40 clusters; merge is greedy complete-linkage (every label of one group must satisfy `same_body` with every label of the other, so A~B~C never merges A with C by chaining). Opt-in; the default constructor behaves as before except for the better `normalize_org` and stable ids.
* `sl_resolution/person_anchor.py`: deterministic anchoring of label-only PERSON subjects (section 3).
* `sl_resolution/stable_ids.py` + `EntityResolver(stable_ids=True)`: stable canonical ids (section 5).
* `core/scripts/resolve_merged.py`: the statistics script.

## 3. Persons: historic pass sponsors (internet_archive)

294 SPONSORS_ACCESS_FOR observations (105 distinct `Last First` labels) had a label-only subject.

Rule (all must hold, otherwise the label stays label-only and is counted with a reason): order-insensitive exact normalised name equals the names of exactly one PersonNumber, and every observation's validity period overlaps a seat period (party/faction history or committee history) of that PersonNumber.

Result: **5 labels / 21 observations anchored** (Feri Yvonne 4069, Geissbühler Andrea Martina 3880, Mettler Melanie 4277, Paganini Nicolo 4222 vs "Nicolò Paganini", Schneider Schüttel Ursula 4123); the adapter's exact match had missed them (diacritics, double surnames, 5 people absent from `politicians.json` but present in `person_interest.json`). **100 labels / 273 observations stay label-only**, all with reason `no_name_match`.

Why so few: the repository has no name for any former member. `person_party_history.json`, `person_committee_history.json` and `wikidata_spine.json` carry only PersonNumbers (3,433 historic numbers) with periods or QIDs, no names. The only PersonNumber-to-name files are `politicians.json` (254), `person_interest.json` (245) and the ledger's own PERSON nodes: 259 names in total. So the 100 unresolved are, by construction, former members (Fridez, Girod, Flach, Friedl, Rytz, Glättli, Brélaz, ...) that cannot be named from data in the repo. Closing this needs a name-bearing source (OData `MemberCouncilHistory`/`Person`, or Wikidata labels for the QIDs in the spine); the matching code is ready and needs only those rows added to `PersonDirectory`. Period overlap never rejected a candidate here; it is a guard that only matters once the directory grows.

## 4. Organisations

### 4.1 Regression cases

All 22 named cases of `findings.test.mjs` (16 must-not-match, 6 must-match) are ported in `core/services/resolution/tests/test_orgmatch.py`, plus 23 cases found while reading merged clusters of the real ledger. The Python matcher differs from the JS one on purpose:

* **ADR-0012 defect not reproduced.** The JS `beforeAddress` dropped any trailing segment of at most two words that contained a place, so "SAC, Sektion Basel" lost its scope before the canton guard and joined the national body. Here a tail is an address only if every word is a place, postcode or street word. Tests: "Touring Club, Sektion Basel" vs "Touring Club Schweiz" does not match; "Pro Natura Sektion Basel" vs "... Bern" does not match; `normalize_org` keeps "sektion basel".
* The shorter name must be wholly contained (JS: >= 60%). Before this, "Eidgenössische Kommission für Denkmalpflege" joined "... für Frauenfragen" (10-member cluster) and "Delta Electronics (Switzerland) AG" joined "Samsung Electronics Switzerland GmbH".
* A two-key name tolerates no extra word ("Institut ... droits de l'enfant" vs "Office de l'Ombudsman des droits de l'enfant").
* Sector words (Architekten, Ingenieure, Informatik, ...) cannot identify alone: 18 unrelated "X Architekten AG" firms formed one cluster. Consortium words (Groupement, ARGE, Consorzio, Ingenieurgemeinschaft) are generic and a consortium never matches a non-consortium: 14 different "Groupement X" bidders formed one cluster.
* Acronyms and numbers count: "BK (PARL,BR,BK)" vs "BR (...)"; "Letzte Aktualisierung: 01.05.2025" vs another date. Standalone form words (Verband / IG / Forum / Fédération) must not point at different bodies ("Verband öffentlicher Verkehr" vs "IG Öffentlicher Verkehr Wil").
* Two different head offices ("Keller AG, Basel" / "Keller AG, Bern") are two firms; `c/o` and `p.a.` introduce a different organisation and are cut off.
* Tokens carried by more than 40 clusters ("ingenieure", "kommission") never justify a match alone.

### 4.2 Effect

| | before | after |
|---|---|---|
| Org clusters | 23,339 | **20,828** (-2,511) |
| Clusters merging 2+ mentions | 1,010 | 2,761 |
| Largest cluster (mentions) | 3 | 9 |
| Org clusters with a Zefix UID | 0 | 64 (130+ mentions); uses the 71-UID offline index through the existing JW gate, not part of the new matching and not precision-checked here |
| Clusters with 2+ roles | 906 | 1,202 |

Cross-source clusters (clusters containing both roles):

| role pair | before | after |
|---|---|---|
| interest register + procurement supplier | 112 | 170 |
| consultation invitee + procurement supplier | 135 | 207 |
| consultation respondent + procurement supplier | 32 | 47 |
| EFK donor + procurement supplier | 23 | 31 |
| EFK donor + interest register | 116 | 140 |
| consultation invitee + interest register | 354 | 504 |
| consultation respondent + interest register | 100 | 136 |
| consultation invitee + EFK donor | 100 | 118 |
| consultation respondent + EFK donor | 48 | 60 |
| consultation invitee + consultation respondent | 322 | 386 |

Role pairs are counts of clusters carrying both roles. A cluster with three roles is counted in three pairs. Procurement suppliers also collapse among themselves: 9,775 supplier mentions become 9,204 clusters.

### 4.3 Top-20 merged org clusters (by distinct labels)

Reading them all: 19 look like one body each (spelling, acronym, language and register-suffix variants). The 6-member "Economiesuisse (Abstimmungskampagne 2022)..." cluster merges campaign-tagged donor labels into the organisation, which is correct for the org but means the label carries a campaign. Nothing in the top 20 was an obvious false merge after the tightening in 4.1; the pre-tightening top 20 had five (the Denkmalpflege/Frauenfragen commissions, "Groupement" consortia, "Architekten AG" firms, an "Letzte Aktualisierung" garbage label cluster, and a VöV / IG öV / Verband Wil mix).

| # | mentions | labels | roles | queued pairs | sample labels |
|---|---|---|---|---|---|
| 1 | 4 | 13 | invitee, respondent, interest | 8 | FRC Fédération romande des consommateurs; Fédération Romande des Consommateurs (FRC); ... |
| 2 | 8 | 12 | invitee, respondent, EFK, interest | 23 | Landschaftsschutz; Stiftung Landschaftsschutz (SL); Stiftung Landschaftsschutz Schweiz; ... |
| 3 | 5 | 10 | invitee, respondent, EFK, interest | 42 | HEV Hauseigentümerverband Schweiz, Zürich; Hauseigentümerverband (HEV) Schweiz; ... |
| 4 | 6 | 9 | invitee, respondent, EFK, interest | 26 | Gewerkschaftsbund; SGB - Schweizerischer Gewerkschaftsbund; Schweiz. Gewerkschaftsbund; ... |
| 5 | 4 | 9 | invitee, EFK, interest | 3 | Strasseschweiz; Strasseschweiz - Verband des Strassenverkehrs FRS; ... |
| 6 | 2 | 9 | invitee, EFK, interest | 0 | Economiesuisse; Economiesuisse (Abstimmungskampagne 2022); ... |
| 7 | 9 | 8 | invitee, respondent, EFK | 74 | SVV Schweizerischer Versicherungsverband; Schweizerischer Versicherungsverband; ... |
| 8 | 7 | 8 | invitee | 66 | IG Detailhandel; Interessengemeinschaft Detailhandel Schweiz (IG DHS); ... |
| 9 | 3 | 8 | invitee, respondent | 36 | ASA Association Suisse d'Assurances; Association Suisse d'Assurances (ASA); ... |
| 10 | 6 | 8 | invitee, respondent, interest | 23 | Pro Senectute; Pro Senectute Schweiz; Pro Senectute Schweiz Suisse Svizzera; ... |
| 11 | 4 | 8 | invitee, respondent | 17 | FER Fédération des Entreprises Romandes; ... FER; ... 98, rue de Saint-Jean |
| 12 | 9 | 8 | invitee, respondent, supplier | 12 | PUSCH; Praktischer Umweltschutz PUSCH; Stiftung PUSCH - Praktischer Umweltschutz Schweiz |
| 13 | 7 | 8 | invitee, supplier | 12 | ZHAW Zürcher Hochschule für Angewandte Wissenschaften; ... (ZHAW) |
| 14 | 6 | 8 | invitee, respondent, interest | 2 | Insieme; Insieme Schweiz/Suisse/Svizzera; Insieme Suisse |
| 15 | 3 | 8 | invitee, EFK, interest, supplier | 1 | Swisscom; SWISSCOM (Schweiz) AG; Public Affairs Swisscom |
| 16 | 3 | 7 | invitee | 62 | Schweizerischer Verband der Umweltfachleute (SVU) and 6 spellings |
| 17 | 5 | 7 | invitee, respondent, interest | 56 | SSR Schweizerischer Seniorenrat; Schweizer Seniorenrat SSR; ... |
| 18 | 7 | 7 | invitee | 48 | Conférence des directrices et directeurs cantonaux (CDAS), incl. truncated "... de la" |
| 19 | 5 | 7 | invitee | 24 | ACSI Associazione consumatrici e consumatori (della Svizzera italiana) |
| 20 | 8 | 7 | invitee, EFK, interest, supplier | 20 | TCS Touring Club Schweiz; Touring Club Schweiz (TCS); ... Suisse Svizzero (TCS) |

"Queued pairs" are baseline-style FS review items touching the cluster; 74 for the SVV cluster means the probabilistic scorer was already unsure about its neighbours, which the conservative matcher resolved by merging only whole-name containment.

### 4.4 Precision sample (30 cross-source merged clusters, seeded)

Sample: unanchored org clusters with more than one label and 2+ roles, `random.Random(20261201)`, listed in `build/resolution/samples.json`. Judged by reading the labels only (no source lookup): 27 look correct, 3 doubtful.

Doubtful:
* `DIANA FEA BV` + `Diana Romande` (procurement supplier + consultation invitee): shared single word "Diana" plus unexplained acronym. Probably wrong.
* `Community Partners International` + `Verein AD Swiss Community`: shared single word "Community" after generic words are removed. Probably wrong.
* `Casafair` + `Casafair Mittelland` (seen in the previous seed, fixed afterwards by treating Swiss regions as places): national body vs regional section.
* `Interaction/StopArmut, Genf` + `StopArmut`: possibly alliance vs member.

Extra sample of 20 supplier-only merges (`samples_suppliers.json`): 18 fine (case, AG/SA, "&"/"und", trailing business line), doubtful: `REECH AG` + `reech GmbH` (different legal form, maybe different firms) and `Consorzio ISPE 2` + `Consorzio ISPE GC-EM 2` (sibling consortia).

Remaining systematic weakness: a name that reduces to ONE distinctive word plus an unrelated bare acronym or word (the two "Diana"/"Community" cases above) still merges, because acronym-prefix forms ("SVV Schweizerischer Versicherungsverband") are legitimate and cannot be told apart cheaply. Estimated residual false-merge rate in cross-source clusters: about 5-10% by this sample, almost all single-token names. Under ADR-0012's standing rule, any published table that names organisations from this resolver still needs a hand audit by someone who did not build it.

Issues in adapter output that this stage cannot fix (not in this package's ownership):
* `fedlex` INVITED_TO organisations include garbage labels: "Letzte Aktualisierung: 01.05.2025", "Generalsekretariat", truncated labels ("Conférence des directrices et directeurs cantonaux de la", "Schweizerische Vereinigung für Kinder- und"), job-title prefixes ("Geschäftsführerin ...", "Vorstandsmitglied des ..."), address suffixes ("JardinSuisse Bahnhofstrasse 94", "... 98, rue de Saint-Jean").
* bkb_procurement `PARL,BR,BK` pseudo-organisations ("BK (PARL,BR,BK)") and persons as suppliers ("Olivier Pereira" / "Pereira Olivier").

## 5. Stable canonical ids

Old: `uuid5` of the sorted member keys, or `org-name:{norm}` / `uid:{uid}` depending on which pass touched the cluster last. Any added mention, or a UID hit, changed the id.

New (`stable_ids.py`, on by default in `EntityResolver`): `uuid5(NS, key)` with key = `<class>|<scheme>=<anchor>` for anchored clusters (`person|parliament/PersonNumber=4052`, `org|zefix/UID=CHE-...`) and `<class>|name=<lexicographically smallest normalised label among the cluster's labels>` otherwise; `class` is person / org (all org node types, so a type re-vote cannot change an id) / the node-type value. Adding a mention changes the id only if its normalised label sorts before every existing one; merging two clusters keeps one of the two old ids. Homonym clusters get `#<smallest member key>` appended. `EntityCluster.stable_key` stores the readable key; `EntityCluster.alt_ids` carries the name-keyed id of an anchored cluster so a consumer holding the pre-anchoring id can redirect (6,426 clusters). Tests: `core/services/resolution/tests/test_stable_ids.py`.

Measured on the real ledger (full vs. full minus efk, cantonal registers and federal-archives consultations): of 57,856 mention keys present in both runs, the old scheme changes the canonical id of 297 and the stable scheme of 175 (-41%). Most clusters are singletons whose id was already stable under both schemes, so the headline percentages (99.5% vs 99.7%) understate the effect on merged clusters. The 175 remaining changes are legitimate: a mention joined a cluster whose smallest normalised label sorts earlier, or two clusters merged. Script: `build/scratch/idstab.py` was a one-off and is not committed.

## 6. Tests

`cd core && pytest packages services apps -q`: 342 passed, 2 skipped (no Postgres / Neo4j). Resolution package: 126 tests (was 85), including the 22 ported orgmatch cases.

## 7. Not done

* No Zefix / LINDAS fetch (no network); UID anchoring rests on the existing 71-UID offline file.
* The 16,986 review-queue pairs are still only a list.
* Persons beyond the badge register are untouched: 683 label-only PERSON mentions remain (group presidents and secretariat staff, cantonal registers).
* The org matcher is a port plus tightening, not a calibrated model; recall is deliberately low.

## 8. Surname / legal-form blocking and link tiers (after the UID-oracle audit)

Changes: `orgmatch.blocked` (surname lone-token, legal-form class conflict, initials), applied in `same_body`; every cross-source org cluster gets a `link_tier` (anchored / exact / fuzzy; policy in `link_tiers.md`). The three audit false merges (Pfister, Theiler, Rahn) are regression tests. `GastroSuisse` / `Gastro Suisse` is not matched by `same_body` before or after this change (distinct key tokens), so it is not a positive control.

Re-run on a fresh ledger (51,446 entity + 129,933 observations), improved mode. Before = same code with `blocked` disabled.

| | before | after |
|---|---|---|
| cross-source org clusters | 1,826 | 1,815 |
| anchored | 57 | 57 |
| exact | 873 | 882 |
| fuzzy | 896 | 876 |
| publishable (anchored + exact) | 930 | 939 |

Cross-source role pairs (clusters), anchored / exact / fuzzy:

| pair | before | after |
|---|---|---|
| interest register + procurement | 3 / 70 / 97 | 3 / 71 / 91 |
| consultation invitee + procurement | 2 / 84 / 121 | 2 / 85 / 118 |
| EFK donor + procurement | 2 / 11 / 18 | 2 / 11 / 18 |
| EFK donor + interest register | 5 / 61 / 74 | 5 / 61 / 74 |

Exact rises slightly because clusters that were fuzzy-merged with a homonym split into an exact cluster plus a singleton. Only about half of cross-source links are publishable; the exact tier has not itself been audited against a second oracle.
