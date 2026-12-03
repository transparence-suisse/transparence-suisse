# Precision audit: cross-source organisation matching

Question this audit tests: does the claim "org clusters that link two or more sources are at least 98% precise" hold (MERGE_PLAN section 5 publication threshold)? Answer from this run: **it cannot be shown; the oracle is too narrow, and the few clusters it can judge are false merges.**

All numbers below come from `build/audit/orgmatch.json` (gitignored; regenerate with the commands at the end).

## Method

* Ledger built with `st_adapters.cli`, resolved like `core/scripts/resolve_merged.py` improved mode (`body_match=True`, stable ids, offline UID index from `core/data/zefix_uids.json`). Person anchoring is skipped (it only changes PERSON nodes).
* Pool: every ORG-type cluster whose member mentions come from at least 2 `source_id`s: **1,826 clusters** (125 distinct source sets; 1,293 of them carry at least 2 distinct labels, 533 are the same label seen in several sources).
* Sample: 200 clusters, **seed 20261201**, stratified by source set with proportional (largest-remainder) allocation, one RNG per stratum.
* Oracle: for each distinct member label, an exact legal-name lookup (lower-cased, whitespace-collapsed) against LINDAS `https://lindas.admin.ch/query`, class `ZefixOrganisation`, property `schema:legalName` (the endpoint `sl_resolution/zefix.py` uses). Labels resolve only if the name maps to exactly one UID. 393 distinct keys, batched, cached under `build/cache/lindas/`, 2 requests/s max, generic User-Agent.
* Classes: CORRECT (>= 2 distinct resolvable labels, one UID), FALSE_MERGE (>= 2 distinct UIDs), UNVERIFIABLE (fewer than 2 distinct resolvable labels).

## Result (n = 200)

| class | clusters |
|---|---|
| CORRECT | 0 |
| FALSE_MERGE | 3 |
| UNVERIFIABLE | 197 (98.5%) |

Unverifiable reasons: 77 with no resolvable label, 52 with exactly one, 68 with a single distinct label (same string in several sources, so there is no merge decision to check).

Precision = CORRECT / (CORRECT + FALSE_MERGE) = 0/3 = 0%, 95% Clopper-Pearson interval **0% to 70.8%**. The lower bound is 0%, far below 98%: **the 98% threshold is not cleared.** With only 3 verifiable clusters the interval says almost nothing; the point estimate must not be quoted as the resolver's precision, and it is also not evidence for the 5-10% estimate in resolution_report.md.

By source pair (a cluster with 3+ sources counts in each of its pairs): the only pairs with any verifiable cluster are lobbywatch+parliament_odata (0 correct, 3 false, 95 unverifiable), bkb_procurement+lobbywatch (0, 1, 9) and bkb_procurement+parliament_odata (0, 1, 7). Every other pair is 100% unverifiable. Full table: `summary.by_source_pair` in the JSON.

## False merges (all 3)

| labels (UIDs) | pattern |
|---|---|
| "F.G. Pfister Stiftung" (CHE-109.721.454); "Pfister & Netzwerk" (CHE-115.846.207); "Pfister & Netzwerk, Zug" | shared distinctive surname, foundation vs firm |
| "H. Theiler GmbH" (CHE-101.502.440); "Theiler Landschaft GmbH" (CHE-110.639.262) | shared surname, two different GmbH |
| "Rahn AG" (CHE-105.949.194); "Rahn AG, Zürich"; "Rahn-Stiftung" (CHE-110.157.804) | shared surname, AG vs foundation |

Common pattern: **a family-name token is the only distinctive token, and legal form or first name differs.** This is the same single-distinctive-token weakness resolution_report.md section 4.4 names (Diana, Community), now confirmed against the register on real UIDs. All three are in lobbywatch/parliament_odata clusters (and one with bkb_procurement).

## What this audit does not cover

* 98.5% of the sample is unverifiable. Exact-name lookup finds a label only when it is spelled exactly as in the register; typical interest-register labels (acronyms, "Verband ..., Bern", associations, cantonal bodies) do not match, and many associations are not in the commercial register under that name at all. Unverifiable clusters are not evidence of correctness.
* The oracle is biased: clusters it can judge are those with spelled-out legal names of firms and foundations, where family-name collisions are common. Precision for associations and federations is unmeasured.
* The sample is proportional, so pairs with few clusters have no or few draws.
* Cluster identity is judged by UID only; a UID change through merger or rename would show as a false merge.

## Proposed second oracle (not implemented)

1. **Lobbywatch organisation ids.** Lobbywatch keeps its own `organisation_id` per body. Where two members of a cluster come from different Lobbywatch ids (or one Lobbywatch id and a different one in the interest register), flag as disagreement; where both share an id, treat as agreement. Independent of names.
2. **Exact address / website.** Compare postal address (street + postcode) or web domain from the source records (Lobbywatch, fedlex respondent lists, procurement awardee records). Equal address and equal domain plus name similarity is strong evidence of agreement; different domains is evidence of a split.
3. **Fuzzy register lookup with hand adjudication.** For labels that miss exactly, query Zefix by distinctive token and have a person who did not build the resolver label a stratified sample (ADR-0012 standing rule). Needed for associations that Zefix carries under another name.
4. Report precision per oracle and per organisation kind (firm, foundation, association), never pooled.

## Recommendations for the resolver (not applied)

1. Do not merge on a lone distinctive token that is a personal surname (single token left after generic words are removed), especially when legal forms differ (AG vs Stiftung vs GmbH) or when a first name or initial is present on one side only.
2. Treat different legal forms (Stiftung / Verein / AG / GmbH) as a blocking feature for the body matcher unless the full distinctive-token sets are equal.
3. Add a regression test with the three clusters above.
4. Keep cross-source org links out of publishable tables until a second oracle yields at least about 200 verifiable clusters with a lower bound of 98% or higher (a clean 200 gives about 98.2%; a clean 100 only about 96.4%).

## Reproduce

```
PYTHONPATH=$PWD/adapters core/.venv/bin/python -m st_adapters.cli --out build/ledger.json
cd release && ../core/.venv/bin/python -m st_release.audit_orgmatch --n 200 --seed 20261201
```

Output: `build/audit/orgmatch.json`. Tests: `release/tests` (no network).
