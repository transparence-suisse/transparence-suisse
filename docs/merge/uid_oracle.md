# UID-register oracle for organisation links (WP11)

Question: can the BFS UID register serve as a second oracle, so that cross-source organisation links (including associations) become verifiable and fuzzy links can be judged? Answer from this run: **no. Exact-name lookup verifies 1% of the sampled clusters; that is too little to support any publication decision, for any tier.**

All numbers are from `build/uid_oracle/sample.json` (gitignored); the aggregates are copied to `release/st_release/data/uid_oracle_summary.json` (tracked). Cluster-level rows contain organisation labels only, no person names.

## Method

* Service: UID public web service, SOAP, `https://www.uid-wse.admin.ch/V5.0/PublicServices.svc` (V5.0, WSDL checked on 2026-12-01), operation `Search` with `uidEntitySearchParameters/organisationName`, `searchMode` Normal, history off. `GetByUID` is implemented in the client but not needed for the verdicts. No login.
* Rate: at most one request per 3.2 s (limit is 20/min). Every response is cached verbatim under `harvest/db/uid_cache/` (gitignored symlink; the number of cached responses is `method.cached_responses_total` in the JSON). The second run of the pipeline was served wholly from that cache (`http_requests_this_run` = 0).
* Pool: the 1,815 cross-source organisation clusters of the resolver (`core/scripts/resolve_merged.py`, improved mode): anchored 57, exact 882, fuzzy 876 (`method.pool_by_tier`).
* Lookup: for each distinct source label, a search by name. A label **resolves** only if exactly one returned UID has a registered name (legal name or other name) equal to the label after whitespace collapse and lower-casing. No similarity, no legal-form normalisation.
* Verdict per cluster: VERIFIED_SAME (at least 2 distinct labels, all resolve, one UID), VERIFIED_DIFFERENT (resolved labels point to at least 2 UIDs), otherwise UNVERIFIABLE. A cluster with one distinct label is UNVERIFIABLE by construction: there is no merge decision to check.
* Sample: 200 clusters, seed 20261201, equal allocation per link tier with small tiers taken whole: anchored 57 (all), exact 72, fuzzy 71. Per-tier figures are therefore not pooled proportionally; the overall row is a sample statistic, not a pool estimate.

## Coverage

| tier | clusters | verifiable | share |
|---|---|---|---|
| anchored | 57 | 1 | 1.8% |
| exact | 72 | 0 | 0% |
| fuzzy | 71 | 1 | 1.4% |
| all | 200 | 2 | 1.0% |

By coarse legal form read off the label text (coverage only, never used for a verdict): AG/SA 1 of 66, Verband 1 of 18, Verein 0 of 10, Stiftung 0 of 18, Genossenschaft 0 of 9, GmbH/Sàrl 0 of 8, other/unmarked 0 of 71. **Vereine: 0 of 10 verifiable.** The associations the oracle was meant to open up are not opened.

Why so low (JSON `unverifiable_reasons`, `label_resolution`):

* 64 of 200 clusters have a single distinct label (the same string in several sources), so there is nothing to compare. This is most of the exact tier.
* Per label: 142 of 431 distinct labels (32.9%) resolve to one UID; 11 are ambiguous; 278 find no exact registered name. By tier the label resolution is 44.7% (anchored), 36.8% (exact) and 23.0% (fuzzy); by form it is 30.0% for Verein (6 of 20) and 26.8% for Verband (15 of 56).
* A cluster needs every label to resolve, or two resolved labels to disagree. Fuzzy clusters merge differently spelled labels, and the variant spellings are exactly the ones that are not registered names ("public affairs swisscom", "swisscom"), so one label resolves and the other does not (65 clusters have exactly 1 of 2 labels resolving).

## Precision

| tier | VERIFIED_SAME | VERIFIED_DIFFERENT | precision | 95% Clopper-Pearson |
|---|---|---|---|---|
| anchored | 0 | 1 | 0 of 1 | 0% to 97.5% |
| exact | 0 | 0 | undefined (0 verifiable) | none |
| fuzzy | 0 | 1 | 0 of 1 | 0% to 97.5% |
| all | 0 | 2 | 0 of 2 | 0% to 84.2% |

The lower bound is 0% in every row and the upper bounds are wide: with one or two verifiable clusters the interval says nothing. The point estimate 0 of 2 must not be quoted as a precision of the resolver.

The two refuted clusters are worth a manual look, since they are the only direct evidence the oracle produced:

* anchored: "Sterbekasse Verband Kantonspolizei Thurgau" (CHE-110.187.691) and "Verband Kantonspolizei Thurgau" (CHE-226.206.018) are two registered entities (a fund and the association). Whether the anchor ties them wrongly or the register keeps a related body separately is a question for a person to adjudicate.
* fuzzy: an 8-label Swisscom cluster in which "Swisscom (Schweiz) AG" (CHE-101.654.423) and "Swisscom AG" (CHE-102.753.938) are two registered companies (operating company versus group parent) merged into one cluster.

## Recommendation

1. **The evidence does not support publishing fuzzy links, or any fuzzy subset.** The oracle verified one fuzzy cluster and it was refuted. No lower bound above 0% exists, and the 98% threshold (MERGE_PLAN section 5) would need roughly 200 clean verifiable clusters.
2. **The oracle cannot validate the exact tier either**: no exact cluster was verifiable. The exact tier's justification stays what link_tiers.md says (identical normalised name by construction), not this audit.
3. Keep fuzzy as an internal lead. The register is a poor oracle for the interest register because association labels are rarely the registered legal name (about 30% of Verein labels resolve, and a cluster needs more than one resolvable label).
4. What could make the oracle useful: (a) normalised-name search (strip legal-form words, place suffixes) to raise label resolution, accepting that this introduces matching judgement into the oracle and must itself be audited; (b) use the UID as a blocking *feature* in the resolver (two labels with different resolved UIDs must not merge), which needs no coverage to be useful as a veto; (c) Lobbywatch ids or hand adjudication of a stratified fuzzy sample by someone who did not build the resolver (ADR-0012), as audit_orgmatch.md already proposes.
5. Limits: names with several registered UIDs are ignored; a UID change through merger or rename would appear as a refutation; the 200-cluster sample is equal-allocation by tier, so tier figures hold for the tier, not for the pool as a whole.

## Reproduce

```
core/.venv/bin/python core/scripts/resolve_merged.py --ledger build/ledger.json --out build/resolution --mode improved
cd release && PYTHONPATH=.:../adapters ../core/.venv/bin/python -m st_release.uid_oracle --n 200 --seed 20261201
```

A full live run takes about 25 to 30 minutes at the enforced rate; repeats use the cache. Tests: `release/tests/test_uid_oracle.py` (offline, hand-made fixtures).
