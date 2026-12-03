# Swiss Lobbying Observatory

**How private interests reach public decisions in Switzerland — traced through
the registers the state already publishes, and the ones it publishes badly.**

Switzerland has no lobbyist register. What it has is a dozen partial registers,
each published separately, most as PDFs that overwrite their predecessor, none
of which references any other. Put together they describe the system fairly
well. This project puts them together.

## The finding that reorganised the project

We began, like everyone else, with votes: 4.4 million individual roll-call
records across six legislative periods. The result was null and it was decisive.
**97.9% of individual National Council votes are predicted by party membership
alone**, leaving about two per cent for every other factor combined — and that
remainder has halved since 2003. Two apparently strong "lobby bloc" signals
turned out to be party-discipline artifacts. A third was worse: it counted
Council of States members in a claim about National Council voting, which is a
false statement of fact about named people.

**The chamber ratifies the parliamentary group — not the committee.** An earlier
version of this file said "the chamber ratifies, the committee decides." A <!-- st-rules: quotes-retraction -->
practitioner review established that this is wrong: 97.9% is evidence of group
discipline, and genuinely contested files are settled later still, in the
Differenzbereinigung between the two chambers under the threat of a referendum —
a stage present in no dataset here. The evidence moved earlier regardless, and
the vote archive is retained as infrastructure rather than as the finding. That pivot is recorded in
[ADR-0007](docs/decisions/0007-influence-pathways-over-votes.md).

## Where the evidence is now

| Stage | What we measure | Records |
|---|---|---|
| **Consultation** | Every federal consultation since 1992 — window length against the VlG Art. 7 minimum, who was invited under Art. 4 Abs. 3, who submitted, and who the administration actually argues with | 2,567 consultations · 36,093 documents |
| **Committee** | Which committee took which business, when, how long it stayed, and how dense that room is in paid ties to the subject it was handling | preconsultation records back to 1990 |
| **Access** | The Art. 69 building-pass register — Switzerland's only formal lobby-access record — including nine years rebuilt from the Internet Archive | 343 passes · 48 archived captures |
| **Groups** | All 139 Art. 63 parliamentary groups (132 subject groups and 7 bilateral): members, chairs, and the organisation providing each secretariat | 3,364 memberships |
| **Interests** | The official register of interests, with its statutory Paid flag, plus the occupation register that carries the employer | 1,980 declarations · 239 occupations |
| **Delegation** | Consolidated federal law that makes a privately written standard binding by reference | 300 acts sampled |
| **Money** | The Federal Audit Office political-finance register, added up for the first time: every disclosed donation to a party or a campaign since the rules came into force in 2023 | 1,405 filings |
| **Procurement** | What the state pays, and to whom — the reverse direction, joined to the lobbying registers for the first time | 30,624 contracts, CHF 29.2bn |
| **Pre-draft** | The stage with no register, partly rebuilt from the government's own messages to parliament | 300 messages read |
| **Cantonal** | The three cantons that publish a machine-readable register of members' interests | 3,338 declarations |
| **1960–1991** | Consultations from the Federal Archives, extending the series by three decades | 569 consultations |

Some of what that produced. These figures come from lead files (system two), which stay on the machine
that produced them and are not in this repository; the figures a reader can reproduce from published data
are on the site and in the release bundle.

- **51.6%** of respondents to consultations appear only in a result report's
  list of names and are never discussed in its body (1,595
  comparable respondent slots, cantons excluded).
- **67%** of sitting members who declare an employer have that employer appear
  nowhere in their own register of interests. It is declared — in the other
  register, the one nobody reads.
- **13 of 132** subject groups are run from a commercial company rather
  than a membership body; two public-affairs firms account for nine of them.
- Restricted to *paid* mandates, only **14.8%** of interest organisations sit in
  one connected component. The Swiss interest network is held together by
  charities and sports foundations, not by an interlocking directorate.

## What a claim has to survive

Two standards, deliberately different because the risks are different.

**Naming a person** requires facts that two public registers state *outright*,
checkable by a hostile reader in about ten minutes, with a right of reply, and
describing a factual role rather than a verdict. Nothing is published on
inference alone.

No person is ever ranked or scored — not by influence, risk, centrality or
anomaly count. That rule is recorded in
[ADR-0008](docs/decisions/0008-naming-organisations-not-individuals.md), which
exists because the project got it wrong four times.

**Structural analysis** carries ordinary research standards — reproducible,
caveated, honest about uncertainty — and needs no naming at all. Most of the
strongest work here is of this kind, which is a feature: influence that operates
through agenda-setting and delegation leaves no named actor by construction.

Enforced by CI rather than by promise: provenance links to primary records,
hardened null models (party-matched, dossier-clustered permutations; exact
hypergeometric tails), Bonferroni correction with results that fail it labelled
*"lead, not a publishable positive"*, explicit caveats, and bit-for-bit
reproducibility from the published data package.

**Searches that came back empty are published beside the results.** Five of them
so far, including the vote null above and the Swiss test of the American
"Copy. Paste. Legislate." method, which finds no verbatim lobby wording in
enacted law. A watchdog that only reports hits is not measuring anything.

**And there is a scoreboard.** [`precedent.json`](public/data/precedent.json) takes
fifteen lobbying cases that journalists proved before this project existed and
asks whether each capability here would have found them. Re-finding a case by
name is only defined for the 7 Swiss cases that name an organisation, and of
those 4 are re-found. The other 8 entries (6 Swiss cases that name no body, and
2 imported techniques with no Swiss case behind them) are reported separately,
not folded into one fraction. Every miss is named in the file with its reason.

## Use it

- **Read:** the data files in [`public/data/`](public/data/) are the evidence layer;
  the public reading site lives in [`../site/`](../site/) and is built only from the
  release bundle (`../release/`), never from this directory. The former static pages
  of this folder were retired before launch.
- **Download:** [`public/data/datapackage.json`](public/data/datapackage.json)
  (Frictionless) describes every resource.
- **Reproduce everything, offline, in one command:**

  ```
  npm ci && npm run build:all && npm test
  ```

  34 build scripts run in dependency order, then the data package is regenerated. A few minutes.
  The order is *derived* from what each script reads and writes, not maintained
  by hand, so it cannot rot — `npm run build:plan` prints it without executing
  anything. `npm run harvest:all` prepends the network-bound fetches;
  `--exports` adds the two slow archive builds nothing published depends on.

- **Two systems (ADR-0011).** `scripts/lib/layers.mjs` classifies every published
  file as a **record** (system one: facts with provenance, concluding nothing) or
  a **lead** (system two: reads only records, and every output is a question with
  named evidence). Tests enforce the boundary: no record carries a verdict field,
  system two makes no network call, and every lead answers four mandatory
  questions — which condition it speaks to and *whose* condition that is, its
  evidence, its retrieval path, and what would explain it innocently.
- **Rebuild one stage:** `npm run build:all -- --only=groups`, or the individual
  scripts `npm run consultations`, `npm run committee`, `npm run finance`,
  `npm run precedent`, `npm run leads`.
- **Honest limit:** `datapackage.json` marks each resource
  `reproducible_from_published_data`. Eleven are not — they derive from harvested
  caches too large to publish. Named per file rather than left to be discovered.

**Scope limit worth stating plainly, and correctly.** The Council of States is
absent from every vote-based analysis here, and that is **our** limitation, not
Switzerland's. An earlier version of this file said the Council of States
"publishes no per-member roll-calls … a limitation of Swiss transparency, not a <!-- st-rules: quotes-retraction -->
choice". That is false, and pre-publication review caught it: the chamber has
voted electronically since March 2014, published named lists for final,
overall and qualified-majority votes from the start, and since 28 February 2022
publishes name lists for **every** vote. What it does not have is a database —
the results appear in the Amtliches Bulletin, so using them means parsing the
Bulletin, which we have not done. The Council of States *is* present in the
committee, group and interest data.

## Method, ethics, right of reply

- [docs/METHODOLOGY.md](docs/METHODOLOGY.md) — sources, statistics, the two
  standards, limitations, and what we searched for and did not find.
- Findings are statistical associations from public records about public
  officials in public roles. Holding outside mandates is normal in Switzerland's
  militia parliament; nothing here asserts wrongdoing.
- **Named in the data?** Open a
  [correction / right-of-reply issue](.github/ISSUE_TEMPLATE/correction.md) —
  handled with priority, tracked publicly, propagated with a change note.
- Decisions are recorded as ADRs in [docs/decisions/](docs/decisions/).

## Licenses

- **Data:** [CC-BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
  Interest-tie data © Lobbywatch, used with attribution and a change notice per
  their [data terms](https://lobbywatch.ch/datenexport/); consultations and law
  from Fedlex; members, votes, committees, registers from parlament.ch open
  data; party finance from the EFK register; identifiers from Wikidata.
- **Code:** MIT (see [LICENSE](LICENSE)).

## Status

Pre-launch. The pipeline, statistics and data package are
functional and tested; publication is pending a final human review.
