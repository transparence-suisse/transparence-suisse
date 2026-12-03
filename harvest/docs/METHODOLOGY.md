# Methodology, sources & ethics

This project turns Switzerland's scattered public disclosure data into
**verifiable, reproducible evidence** about how private interests reach public
decisions. It is an evidence instrument, not a verdict machine. Read this
before citing anything.

## Start here: what we searched for and did not find

A measuring instrument that only ever finds things is not measuring. Four
searches came back empty and are published with the same prominence as the
results:

- **Lobby influence in floor votes.** No signal beyond party discipline.
  **97.9% of individual National Council votes are predicted by faction
  membership alone**, leaving roughly 2% for every other factor combined — and
  that residual has halved since 2003. Two earlier "significant" voting-bloc
  findings turned out to be artefacts (non-voting members counted in claims
  about how groups voted) and were retracted; every voting-bloc finding is now
  null. See ADR-0007.
- **Interest disclosure when speaking** (Art. 11 ParlG). The rule requires a
  matter to affect a member *directly*. Swiss organisation names are built out
  of policy vocabulary, so title matching cannot separate "this bill concerns
  my organisation" from "this bill is in my policy area". The named list ships
  empty and the reason is recorded in the data file.
- **External drafting provenance** in document metadata. 150 consultation
  documents inspected; 100 carried an author field, all natural persons, none
  pointing outside the administration.
- **How parliamentary business ends.** `BusinessStatus` is effectively a
  constant across ~67,000 records, so legislative mortality cannot be profiled
  from it.

**The vote null is why the project looks where it now looks.** The chamber
ratifies a decision taken earlier; so the evidence has to come from earlier.

**Corrected after review.** This project said for months that "the chamber
ratifies, the committee decides." The second half is wrong. What the chamber
ratifies is the **parliamentary group**: 97.9% is a measure of group discipline,
not of committee authority. Contested files are settled later again, in the
Differenzbereinigung under referendum threat — a stage this project does not
observe at all. The committee matters, but it is not where the decision lands.

## Where the evidence comes from now

| Pathway | What is measured | Source |
|---|---|---|
| Pre-parliamentary phase | Every federal consultation since 1992: window length against the VlG Art. 7 minimum, who was invited under Art. 4 Abs. 3, who actually submitted, and whether it reached a legal act | Fedlex SPARQL |
| Access | The Art. 69 ParlG building-pass register — Switzerland's only formal lobby-access record — including nine years rebuilt from the Internet Archive | parlament.ch, Internet Archive |
| Interests | The **official** register of interests, with its statutory Paid flag and per-row modification dates | parlament.ch OData `PersonInterest` |
| Structure | Committee composition and rapporteur assignments against that register | parlament.ch OData |
| Delegation | Consolidated law that makes privately written standards binding | Fedlex |
| Committee stage | 35,233 preconsultation records back to 1990: which committee took which business, when, how long it stayed, and how dense that room is in paid ties to the subject it was handling | parlament.ch OData `Preconsultation` |
| Main employment | What sitting members do for a living and who employs them — the field the register of interests does not carry | parlament.ch OData `PersonOccupation` |
| Consultation engagement | Whose submission the administration actually argues with: mentions of each respondent in the body of the result report, outside the list of submissions | Fedlex result reports (PDF) |
| Money | Every disclosed contribution to a party or a campaign since federal transparency rules came into force in 2023 — 1,405 filings, published as one spreadsheet each and never added up | EFK political-finance register |
| Parliamentary groups | All 132 Art. 63 subject groups: members, chairs, and the organisation providing each secretariat, joined to the pass register and the register of interests | parlament.ch group register (monthly PDF) |

### Two registers, one of which nobody reads

The register of interests is the document journalists, watchdogs and this
project all opened to answer "who pays this member". It is the wrong document:
**101 of 151 sitting members who declare an employer (67%) have that employer
appear nowhere in their own interest register.** Both facts are published by
the same parliamentary service, in two different registers, and the one that
gets read is not the one carrying the employer. This is not a compliance
finding — Art. 11 ParlG requires the two declarations separately, so nothing
has gone undeclared — and no member is named for it. It measures the
completeness of the document the public actually consults.

### One network, or many?

Every declaration links a parliamentarian to an organisation. Collapsing the
people out gives a graph of organisations connected by shared membership.
Across all declarations, **50.7% of 1,824 organisations sit in one connected
component**. Restricted to mandates the register flags as *paid*, that falls to
**14.8%**, across 164 separate components.

The connectedness is civic, not economic: what holds the full network together
are charities, sports and cultural foundations. On this evidence there is no
single interlocking directorate running through the Swiss parliament — a
negative worth stating as plainly as a positive.

Organisation-level throughout. Per-person network scores existed in an earlier
version of this project and were deleted: ranking named individuals by a
centrality metric is a verdict dressed as arithmetic, and it fails the standard
applied to naming everywhere else here.

### The five doors

Switzerland has no lobbyist register. It has five separate entitlements in five
separate registers, none of which references any other: a **paid mandate** held
by a sitting parliamentarian, an **Art. 69 pass** to the non-public parts of the
parliament building, the **secretariat** of an Art. 63 parliamentary group, a
standing place on **consultation addressee lists**, and a submission the
administration **argues with** in its result report.

Each is lawful and ordinary. What is published nowhere is how many of them one
body holds at once, because no register joins to another. Of 1,237
organisations appearing in at least one, **28 interest bodies hold three or
more** — the peak associations on both sides of Swiss corporatism, plus a
handful of counter-interests. Cantons, state bodies and parties are typed and
reported separately: a canton is invited to every consultation because the
constitution requires it, and counting that as lobbying access would be a
category error.

It counts doors, not influence. Holding four lawful routes into the process is
not evidence that any was used.

### Matching organisation names is where this kind of project gets people wrong

Joining bodies across registers by name is the single most dangerous operation
here, because a false join becomes a false statement about a named person. The
first version of the parliamentary-group join accepted a single shared word and
produced **six false pairings out of eighteen named cases**: a cantonal trade
association joined to the national one on *Gewerbeverband*, a climate alliance
to a film-industry alliance on *Allianz*, Amnesty International to a
bio-certification body on *International*, two unrelated firms on *Consulting*,
and the national home-care umbrella to the private-provider association on
*Spitex*.

The rule now requires the shorter name to be almost entirely contained in the
longer one, allows the longer at most one extra distinctive word, treats
category words as non-identifying, and rejects any pair where a place appears on
only one side.

Places took two passes to get right. Swiss bodies carry their head office after
a comma (*Pro Familia Suisse, Berne*) and their **scope** without one
(*Hauseigentümerverband Zürich* is the cantonal section, not the national body).
Treating every city as noise merged the two; treating none as noise split a body
from itself. A trailing segment is now stripped as an address only when it is a
bare place name or carries a postcode or street word — which also keeps
*SSC, Swiss Shippers' Council* from being reduced to "SSC". A single weak word
is not an identity either: *Auto AG Uri* reduces to `{auto}` and matched every
organisation with "Auto" in its name.

Joining 9,788 procurement suppliers to the registers then broke it twice more.
A **place name was still acting as an identifier**, so "ETH Zürich" matched
"Zürich Versicherungsgesellschaft AG" and "Tozzo AG Aargau" matched "TCS
Aargau" — places are now disqualifiers only, never keys. And a name that
reduces to a **single distinctive word** is trivially contained in any longer
name sharing it: "Pro Familia Schweiz" reduces to `{familia}` and matched
"bio-familia AG Nahrungsmittel"; "Swiss Institute for Global Affairs" reduces
to `{global}` and matched "Global IT AG". A single-token match now needs the
longer name to add nothing distinctive, or to literally contain the shorter.

The matcher lives in `scripts/lib/orgmatch.mjs` so every register-to-register
join uses the same rule, and all twenty-four cases are pinned as regression
tests.
The cost is under-counting, which is the right direction for a claim that
carries a name.

## Prior journalism is the only ground truth this field has

Nobody publishes a labelled dataset of influence. There is nothing to train on
and nothing to score against, which is how a project like this ends up measuring
whatever its data happens to allow and calling it a finding.

The closest thing to ground truth is what reporters already proved. So the
project keeps a **cited corpus of documented cases**
(`scripts/data/known_cases.json`), and it does four jobs at once:

1. **Benchmark.** Each case declares the technique it exemplifies and, where one
   exists, the capability that ought to surface it plus a machine-checkable
   probe into that capability's published output. Organisation probes use the
   same conservative matcher as every other join, so the benchmark cannot pass
   on a looser rule than the findings do. Current score: **9 of 15 caught.**
2. **Blind-spot register.** The six misses are the useful half, and they sort
   into three kinds — a limitation of our method (a single ghostwritten text
   leaves no textual trace), a capability we have not built yet (the
   pre-draft working groups, the commercial-register cross-check), and
   **two techniques no Swiss watchdog can see at all**, because the country
   keeps no register of gifts, travel or hospitality and requires no
   declaration of shareholdings. Naming which is which is worth more than a
   coverage number.
3. **Watchlist.** Organisations prior reporting already placed inside a
   lobbying structure are monitored continuously by the heartbeat, which reports
   when one appears in a register it was not in before — rather than being
   rediscovered from scratch each run.
4. **Typology and attribution.** Every case carries the technique it
   instantiates and links to the journalism that established it. None of this
   work is ours, and the corpus says so.

A pass in the benchmark means our data contains the structure the reporting
described. It does not mean we would have noticed it unaided. Detection is not
journalism.

### Methods borrowed from people who found these stories first

Three capabilities here come from reading what investigative journalists and
watchdogs actually did, rather than from what the data happened to allow.

**Coordinated text.** The 2015 Kazakhstan affair — a PR agency drafted a
National Councillor's interpellation for a foreign client — surfaced only
through leaked e-mail. No register showed it and none would today. But drafting
is rarely done once, and the trace is text. Comparing the full wording of all
8,203 interventions of the current term finds 22 **coordinated slates**: three
or more near-identical texts from three or more parties, filed within two days,
with consecutive business numbers proving simultaneous submission. The technique
is normal and open; the census did not exist.

**Who is behind the committee.** Transparency International Switzerland's 2019
report named referendum committees "ohne klar zuweisbaren Absender" as a core
gap of the post-parliamentary phase. It was unanswerable then, because federal
disclosure did not exist until 2023. Of 212 committees, 47 draw at least 60% of
their disclosed funding from one organisation that is not themselves.

**Standing advisory bodies.** The *politischer Beirat* and *Groupe de réflexion*
structure has been reported one case at a time for a decade. It has no category
in the register, so it had never been counted: 101 organisations, 75
parliamentarians, 40% of the declarations paid.

Sources for the method survey: GIJN's guides to investigating foreign lobbying
and fossil-fuel lobbying, Transparency International Switzerland's *Lobbying in
der Schweiz* (2019), and the LobbyFacts/Corporate Europe Observatory approach of
re-publishing an official register in a form that can actually be queried.

### Follow the money the other way

Every register here asks who is paying to reach the state. Federal procurement
asks the reverse — which private bodies the state itself pays. Switzerland
publishes every central-administration contract above CHF 50,000: **30,624
contracts worth CHF 29.2 billion** over 2021–2023, joined to nothing.

**57% were placed without competition.** 2,484 contracts worth CHF 694 million
buy advice, studies, expertise or communications — the administration
purchasing exactly the kind of input lobbying otherwise supplies for free.

Matching suppliers against the influence registers finds **122 bodies on both
sides**. The two largest Swiss public-affairs agencies are among them: one runs
five parliamentary group secretariats, holds a building pass, and is paid CHF
4.2m by the administration it lobbies; the other runs four and is paid CHF 496k.

None of that is wrongdoing, and an administration buying expertise buys it from
the bodies that have it — which are the bodies with an interest. The point is
that the combination appears in no register.

### The money, and where it stops

Switzerland was the last country in Europe with no federal political-finance
transparency. Art. 76b ff. BPR changed that in 2023, and the rules are narrow
in ways that are themselves the policy: a donation is disclosed above **CHF
15,000**, a campaign committee reports nothing until it spends **CHF 50,000**,
and cantonal and municipal politics — where most Swiss politics happens — are
not covered at all. A committee that splits itself into several committees, each
under the reporting floor, discloses nothing, and whether that happens is not
measurable from the register.

So this is not a picture of political money. It is a picture of the part above
the thresholds, and every figure on the money page says so.

Private individuals are counted and never named, under
[ADR-0008](decisions/0008-naming-organisations-not-individuals.md). The statute
publishes those names at the source; that is a judgement about disclosure, not a
licence for this project to mirror a searchable donor database of private
citizens. Organisations are named, because an organisation contributing to a
campaign is an organisation acting politically.

### What was shipping that should not have been

An audit of `public/data/` on 9 September 2026 found **fifteen files published
alongside the evidence layer that contradicted its standards**, plus a scoring
field in the project's most-read table.

They fell into three groups. Some attached a score or a label to a named
individual — `politician_influence.json` gave every member an
`influence_score`, `network_influence_hubs.json` labelled named members
*"Lobby hub"*, and `politicians.json` itself carried `influence_score` for 250
of 254 members. Some rested on the vote analysis this project retracted:
`politician_network_links.json` recorded 5,000 pairwise vote-alignment edges,
`voting_anomalies.json` gave named members an `anomaly_type` and a `severity`.
And some had no source at all: `lobbying_influence.json` reported
`total_meetings` and `unique_politicians_contacted` per organisation, and no
Swiss register records meetings.

All of it is deleted, and the generator no longer writes any of it. The reason
it survived the pivot is worth stating plainly: **these files appeared in no
manifest and were covered by no test.** Three tests now close that gap — the
retracted filenames are banned by name, every file in `public/data/` must be
declared in the data package, and no published JSON may carry a scoring or
verdict field (`influence_score`, `risk_score`, `severity`, `anomaly_type`,
`capture_score`, and the rest).

Publishing something nobody reviews is how a watchdog becomes the thing it
watches.

## Two evidentiary standards

These are deliberately different, because the risks are different.

**Claims about named individuals** must rest on facts that two public registers
*state outright*, be checkable by a hostile reader in about ten minutes, carry a
right of reply, and describe a factual role — never a verdict. Nothing is
published on inference alone. We learned this the hard way: an earlier version
named Council of States members in claims about National Council voting, which
is a false statement of fact about a person, and it was the single largest
exposure in the project.

**Structural and systemic analysis** carries ordinary research standards —
reproducible, caveated, honest about uncertainty — and needs no naming at all.
Most of the strongest work here is of this kind. It describes the machine
rather than catching individuals in it, and that is a feature: the deepest
influence operates through agenda-setting and delegation, which by definition
leave no named actor.

## Rules that are enforced, not merely stated

- **Reproducible from published data.** Every number regenerates from the data
  package; statistical tests use a fixed seed.
- **A label must match its methodology.** A result that does not survive
  multiple-testing correction is never called "significant" — the register,
  the page and the feed all say "lead — uncorrected". A test enforces it.
- **Personal data is minimised in code.** Author names found in PDF metadata are
  counted and never published. Files that scored named individuals for
  "severity" were deleted outright.
- **Every published artifact appears in `datapackage.json`.** Artifacts sitting
  in `public/data/` with no manifest entry is exactly how the profiling files
  once shipped unreviewed.
- **Retractions stay visible.** Withdrawn claims are marked as withdrawn, with
  the original text kept for the record, not quietly deleted.

## Known limits

- **National Council only.** The Council of States publishes no per-member
  roll-calls as open data, so half the parliament is structurally invisible.
  That is a limitation of Swiss transparency, not a choice.
- **Interest data is a present-day snapshot.** It cannot be back-dated, so
  historical comparisons read as recruitment-pipeline signals, never as ties
  that existed then.
- **Fedlex linkage improves over time.** Traceability from consultation to act
  rises from about 20% before 2005 to about 77% after 2020. Any comparison
  across groups must be stratified by era or it measures the archive, not the
  world.
- **Sector labels are keyword-based** on both bill titles and interest names,
  and both sides can be mislabelled.
- **Extraction from PDFs under-detects.** Where two documents are matched by
  name, rates are floors.

## Sources and licence

Interest ties and organisations from [Lobbywatch](https://lobbywatch.ch)
(CC-BY-SA 4.0, used with attribution and change notice); members, committees,
votes, transcripts and the official interest register from
[parlament.ch open data](https://www.parlament.ch/en/services/open-data-web-services);
consultations and consolidated law from [Fedlex](https://fedlex.data.admin.ch);
party finance from the EFK; commercial-register publications from
[SHAB](https://www.shab.ch); historical building-pass registers from the
Internet Archive. The derived data package is CC-BY-SA 4.0.

**Not competing:** systematic detection of undeclared mandates belongs to
Lobbywatch, which does it with journalistic verification and a right-of-reply
process a solo project cannot match; voting analytics belong to
[smartmonitor.ch](https://smartmonitor.ch). We build harvesters to share, not
to duplicate.

## Right of reply

Anyone named may request a correction. Corrections are published alongside the
entry they concern.
