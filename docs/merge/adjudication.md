# Hand adjudication of cross-source organisation links

`link_tiers.md` keeps `fuzzy` links unpublished until an oracle independent of the resolver gives a verified precision. The UID oracle cannot verify most associations, so the oracle here is a person: the project owner, who did not build the resolver, judges a blind random sample.

## Sample

`release/st_release/data/adjudication_sample.json`, drawn by `python -m st_release.adjudicate sample` from `build/resolution/cross_source_links_improved.json` (improved mode, `core/scripts/resolve_merged.py`) with a fixed seed:

* 120 `fuzzy` clusters and 80 `exact` clusters (exact is published, so its precision is checked too). `anchored` clusters are not sampled: a stable key ties them.
* Clusters with a label that looks like a natural person are dropped before drawing and counted in `dropped_person_like` (rule 1: persons are not part of this exercise). Heuristic: 2-4 words, no legal form, no organisation word, and a title, dotted initials or a parliamentarian surname from the orgmatch lexicon. It is conservative, so some organisations named after a person are dropped too; that biases nothing towards a better precision.
* Each cluster stores its labels with the sources each was seen in, stated legal forms, roles, source ids, any anchor, and the tier. The tier is in the file for the report only.

## Review

```
python -m st_release.adjudicate serve      # http://127.0.0.1:8765, bound to localhost only
```

The page shows labels grouped by source, legal forms and roles, with search links (Zefix, UID register, web search). It never shows the tier, and cases come in a seeded shuffle that does not depend on tier. Buttons or keys `1` gleiche Organisation, `2` verschiedene, `3` unklar, an optional note, `←`/`→` to page. Every answer is written at once to `adjudication_labels.json` (atomic replace); restarting resumes at the first unanswered case. The page loads nothing from external hosts (the search links are opened by you in a new tab).

Judging: "same" means the labels name one legal or organisational body (a section or a successor under the same name still counts only if the sources mean the same body). Use "unclear" when the searches do not settle it; do not guess.

## Decision rule

```
python -m st_release.adjudicate report     # writes data/adjudication_summary.json
```

Per tier: precision = same / (same + different), with the Clopper-Pearson 95 % interval; `unclear` is counted separately and excluded from the ratio (a large unclear share is itself reported and weakens any claim).

1. **Fuzzy links stay unpublished unless the lower 95 % bound of the fuzzy tier is at least 0.95.** With 120 cases that needs at most 1 "different" among 120 (120/120 gives 0.970, 119/120 gives 0.954, 118/120 gives 0.941). If it holds, publication still needs a separate decision and an entry in the allowlist; the bound applies to this resolver version and data snapshot only and must be redrawn after any rule change.
2. **Any "different" in the exact tier triggers a review of the exact rule** (the false pairs are read, the normalisation or legal-form rule is changed or the tier is demoted), and the sample is redrawn afterwards. The report prints the exact-tier bound as well.
3. Whatever the result, the numbers published about this audit come from `adjudication_summary.json` (rule 2 of CLAUDE.md), and a tier remains a property of the link, never evidence about a person (rule 1).

## Files

| file | content |
|---|---|
| `release/st_release/adjudicate.py` | sampling, server, report |
| `release/st_release/adjudicate_page.html` | the review page (no external requests) |
| `release/st_release/data/adjudication_sample.json` | the sample |
| `release/st_release/data/adjudication_labels.json` | the human answers: `{"labels": {cluster_id: {verdict, note}}}` |
| `release/st_release/data/adjudication_summary.json` | report output |

## Zweites Orakel: Modellprüfung (2026-12-02)

**A model is not an independent human reviewer.** The labels below were set by Claude (Opus 5.5, WP24). The model did not build the resolver, but it shares a vendor with the tooling that did, and it can be wrong in a consistent way. Its labels are a second, documented oracle next to the human ones, not a substitute for them. Rule 1 of the decision rule still needs a human-verified bound before fuzzy links are published.

**Method.** All 200 clusters were judged blind: no `tier` field, and the human file was not opened until all 200 labels had been written. Evidence came from the Zefix REST firm search (`www.zefix.ch/ZefixREST/api/v1/firm/search.json`, at most one request per second, no login), the Zefix firm detail (former names, legal form 9 = branch), the label text, roles and legal forms. simap labels were checked against `build/ledger.json`: `source_record_id` `authority/…` marks a contracting authority. Verdicts, notes and evidence are in `release/st_release/data/adjudication_labels_model.json`. The `comparison` block of that file holds every number in this section.

Conventions the model used:
* A Zweigniederlassung (Zefix legal form 9) is not a separate legal person. Labels that name a firm, with or without a canton or seat suffix, count as **same** when Zefix has one head office of that name and the other same-name UIDs are its branches. A label that names the branch itself (for example "WBI AG Zweigniederlassung Regensdorf") is judged as the branch.
* A change of legal form or a rename under one UID counts as **same** (Büeler Fischli GmbH→AG, Alpuriget Sagl→SA, Sunrise UPC GmbH→Sunrise GmbH, TCS Swiss Ambulance Rescue SA→TCS Ambulance Holding SA).
* A single-label cluster (the same string in several sources, 53 of the 80 exact clusters) counts as **same** when the name is distinctive. AG, GmbH and cooperative names must be distinguishable nationwide (Art. 951 OR).

### Counts

| tier | n | same | different | unclear |
|---|---|---|---|---|
| exact | 80 | 80 | 0 | 0 |
| fuzzy | 120 | 90 | 18 | 12 |

### Agreement with the human labels

The human file held 51 answered clusters at comparison time (21 exact, 30 fuzzy). All 51 overlap with the model labels.

| human \ model | same | different | unclear |
|---|---|---|---|
| same | 36 | 2 | 4 |
| different | 1 | 1 | 0 |
| unclear | 3 | 4 | 0 |

Raw agreement over 3 classes is 0.73 (κ = 0.19). On the 40 clusters where both gave same or different, agreement is 0.93 (κ = 0.36). κ is low because "different" is rare and the two oracles use "unclear" differently: the human used it where the model decided, and the reverse. Read κ as indicative only.

Disagreements (H = human, M = model):

| # | tier | labels (short) | H | M | M's reason |
|---|---|---|---|---|---|
| 131 | exact | Techdata AG / AG (BE) / SA / SA (VD) | different ("mehrere kantone") | same | Zefix: head office Techdata AG Bern (CHE-103.235.155). Zürich, Genève and Lausanne are branches of the same legal person. |
| 28 | fuzzy | Construction et Génie Civil S.A. / Génie Civil et Construction S.A. / GÉNIE CIVIL CONSTRUCTION MODERNE | same | different | Three distinct, generic firm names. None is in Zefix and nothing links them. |
| 107 | fuzzy | Fondation Terre des hommes / terre des hommes Schweiz, Basel | same | different | Tdh (Lausanne foundation) and terre des hommes schweiz (Basel association, CHE-105.815.576) are separate organisations. |
| 2 | fuzzy | STEP, Basel / STEP | same | unclear | Basel may denote a branch of the international society. |
| 30 | fuzzy | Schweizerische Sportmittelschule Engelberg AG / "Sportmittelschule Engelberg" | same | unclear | The bare name could also be the separately registered Stiftung (CHE-113.968.294). |
| 43 | fuzzy | polsan AG / "polsan AG / Jungfreisinnige" | same | unclear | The second label names two bodies. |
| 60 | fuzzy | Familie Haldimann Stiftung / Haldimann Stiftung | same | unclear | "Haldimann Stiftung" is not registered under that name. |
| 14 | fuzzy | furrerhugi.ag variants, "Partner furrerhugi.ag" | unclear ("some names feature partners") | same | One firm (CHE-371.877.923). "Partner" is a role prefix. |
| 81 | fuzzy | Netzwerk Kulturerbe Schweiz (DE / DE;FR;IT) | unclear | same | The same network in three languages. |
| 99 | fuzzy | Alpinfra, Bern / alpinfra, Hilfe für Berggemeinden | unclear | same | One aid organisation. |
| 9 | fuzzy | Regensdorf / WBI AG Zweigniederlassung Regensdorf | unclear | different | A place name against a branch of WBI AG. |
| 17 | fuzzy | ERR Raumplaner AG / "Schweizer Raumplaner-" | unclear | different | A planning firm against a truncated federation name. |
| 20 | fuzzy | IG Öffentlicher Verkehr Wil (SG) / … Schweiz | unclear ("regional vs national") | different | A regional IG and a national IG are distinct bodies. |
| 100 | fuzzy | Gemeinde Flims (SKK …) / Landschaftsarchitekten AG / SKK Landschaftsarchitekten AG | unclear | different | The simap label is a contracting authority, and one label is truncated. |

Both oracles agree on Sterbekasse vs Verband Kantonspolizei Thurgau (#87, different).

### Precision per tier (same / (same + different), Clopper-Pearson 95 %, `st_release.stats.clopper_pearson`)

| labels | tier | same | different | unclear | precision | 95 % lower | 95 % upper |
|---|---|---|---|---|---|---|---|
| human only | exact | 20 | 1 | 0 | 0.952 | 0.762 | 0.999 |
| human only | fuzzy | 22 | 1 | 7 | 0.957 | 0.781 | 0.999 |
| model only | exact | 80 | 0 | 0 | 1.000 | 0.955 | 1.000 |
| model only | fuzzy | 90 | 18 | 12 | 0.833 | 0.749 | 0.898 |
| combined | exact | 79 | 1 | 0 | 0.988 | 0.932 | 1.000 |
| combined | fuzzy | 96 | 16 | 8 | 0.857 | 0.778 | 0.916 |

"Combined" uses the human verdict where it exists and is not unclear, and the model verdict otherwise. On any of the three readings the fuzzy tier misses the 0.95 lower bound of decision rule 1 by a wide margin, so fuzzy links stay unpublished. The human-only bounds rest on 21 and 30 cases and settle nothing yet. Under decision rule 2, the human "different" on #131 already triggers a review of the exact rule.

### Patterns

**Exact tier.** The model found no "different". The single human "different" (#131 Techdata) is the canton-suffix pattern: simap appends the canton of the address, so "Techdata AG (BE)" and "Techdata SA (VD)" point to the Bern head office and to its Lausanne branch. These are separate UIDs but one legal person. The same pattern sits in clusters the model labelled same: #126 Kraftwerke Oberhasli AG (BE), #157 Verkehrsbetriebe Luzern AG (LU), #121 Transports Publics Neuchâtelois SA (NE). It also sits in the single-label clusters whose firm has branches in other cantons with their own UIDs (#127, #132, #136, #139, #148, #150, #153, #154, #158, #159, #160, #162, #167, #177, #199). A rule fix has to decide which unit counts:
* If the legal person counts, the canton suffix is harmless, and the check is that Zefix has exactly one head office (legal form ≠ 9) for the normalised name.
* If the registered unit (UID) counts, every label with a canton suffix that differs from the head office canton, and every bilingual AG/SA pair, needs a UID lookup before it can be exact.

**Fuzzy tier.** The model's 18 "different" verdicts fall into these patterns:
1. **simap contracting-authority labels merged with suppliers.** Labels in the form `Authority (representative) (canton)` carry the representative firm's legal form and get merged with that firm as supplier: #24 Gemeinde Pfäffikon ZH (F. Preisig AG), #89 Gemeinde Erlenbach (Enerpeak AG), #100 Gemeinde Flims (SKK Landschaftsarchitekten AG). Text in brackets in `authority/` labels should never feed the name match.
2. **Parent vs subsidiary, or holding vs operating company.** #25 ipso Bildung Holding AG vs ipso Bildung AG, #114 Gruner Holding AG vs Gruner AG.
3. **Separately registered funds and sections.** #87 Sterbekasse vs Verband Kantonspolizei Thurgau, #94 SVIT Romandie vs SVIT Schweiz.
4. **A firm name contained in a longer, different firm name.** #4 Emil Egger AG vs Emil Egger Romandie SA, #90 Maturi e Sampietro SA vs Sampietro SA, #79 OIKEN SA vs "Sogaval SA, société gérée par OIKEN SA", #38 Sonnenhof AG vs Tierklinik Sonnenhof AG.
5. **Generic or truncated tokens.** #75 "LABOR", #9 "Regensdorf", #17 "Schweizer Raumplaner-", #113 "Commerce Suisse" vs itp commerce ag, #28 reordered generic construction names.
6. **Regional vs national, or a shared brand with separate bodies.** #20 IG ÖV Wil vs Schweiz, #107 Terre des hommes Lausanne vs terre des hommes schweiz Basel.

The model's 12 "unclear" verdicts are mostly bare names that match two registered bodies, such as an AG and a Stiftung (#30, #64), truncations (#11, #88), and labels that join two bodies (#43).

## Entscheid (2026-12-02)

- **Stufe `exact`:** bleibt veröffentlicht. Fall #131 (Techdata, BE und VD) haben Mensch und Modell verschieden beurteilt. Zefix zeigt dieselbe juristische Person mit Hauptsitz und Zweigniederlassung; der Fall zählt deshalb als «gleich». Die Präzision der kombinierten Urteile liegt bei 0,988, mit unterer 95-%-Schranke 0,932.
- **Stufe `fuzzy`:** bleibt unveröffentlicht. Die untere Schranke liegt bei jeder Lesart unter 0,95.
- **Behobene Fehlerquelle:** simap-Auftraggeber mit angehängtem Vertreter, zum Beispiel «Gemeinde Wohlen (Publis AG)». Der Adapter entfernt den Vertreter jetzt (`authority_name`, mit Test). Diese Etiketten hatten Behörden mit Lieferanten verknüpft.
- **Einschränkung:** Die Modellprüfung ist keine unabhängige menschliche Prüfung. Mensch und Modell stimmen in 93 % der Fälle überein, in denen beide entschieden haben.
