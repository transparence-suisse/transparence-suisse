# ADR-0010 — The adversarial review loop: what it found, and when it stops

Status: ACCEPTED · 2026-09-10

## What was run

Four rounds, fourteen independent reviewers, each given a deliberately
restricted dossier so it could not inherit the project's own framing.

| Round | Reviewers | What it produced |
|---|---|---|
| 0 | architect (filenames only), member of the public (rendered pages only), political scientist (claims only), data journalist (no conclusions) | a bolded false claim about cantonal finance law, a page contradicting itself on a headline count, truncated sentences, two percentages on different denominators |
| 1 | media lawyer for a named MP, public-affairs practitioner, hostile methodologist, rival watchdog | a claim saying 98 where its table said 72 (plus five more), 109 people named inside non-results, a second false claim about Swiss transparency, a chamber baseline dividing by more people than the chamber holds, a correction threshold computed over half the tests |
| 2 | four reviewers, prose-only briefs with no numbers | unanimous: reframe from lobbying watchdog to record-keeping audit |
| 3 | dissenter, anonymity tester, transition architect, referee | the dissenter overturned round two's unanimity; a legal point about authorship was overturned; a red-team prediction was tested and half-confirmed |
| 4 | standard-breaker, headline red team, meta-reviewer | the standard sent back for thresholds and sources; **the headline finding refuted** (see below); the loop told to stop |

## What round four cost the project

The best finding this project had — *23 of 40 coordinated slates sit inside one
registered parliamentary group, and in all 23 that group's secretariat is
provided by an outside organisation* — is withdrawn. The red team predicted the
failure without seeing the data; the test confirmed it:

- **84.2%** of all 139 registered groups have an outside-run secretariat. Of the
  23 attributed slates, **19.4 were expected** to sit in such a group by chance.
  **19 did.** The observation is the base rate.
- Two members of parliament drawn at random **share a group 82% of the time**
  (139 groups, 242 members, median 12 groups per member). A permutation null
  reaches the observed attribution rate with **p = 0.45**.
- The claim was also miscounted: 19 of 23, not 23 of 23. Four of those groups
  have no outside host at all — the register repeats a group's own name in the
  address block, and one entry named a private individual. The parser now
  rejects both.

It is published as `slate_attribution.json`, as a refutation, because it
forecloses the same claim for anyone else who tries it. Five tests pin it.

## The lesson, stated so it generalises

**A conditional without its marginal is not a finding.** "N of N have property
P" says nothing until the share of the population with P is on the same page.
This project reported one and not the other, and would have published it.

## When the loop stops

**Stop when a round produces no defect traceable to a specific location in the
artefact** — when its output is adjudication of earlier reviewers, framing
opinion, or restatement rather than a correction to a claim, a number, or a
retraction.

Round three already met that rule; round four earned its cost only because it
reviewed something newly written rather than something already reviewed. **There
is no round five.** Review becomes trigger-based from here: fired by a new
claim or new data, not by schedule.

## What replaces it

- Recurring defect classes become standing tests: claim-versus-table equality,
  the named-person-in-a-non-result guard, the undeclared-file guard, and now the
  base-rate guard.
- Three reviewer roles are kept for triggered use: the **public-affairs
  practitioner** (the only role that named things the project was not measuring
  at all), the **dissenter** (the cheapest correction for correlated agreement),
  and the **media lawyer for a named subject** (naming harm is irreversible and
  not automatable).
- Retired: the filename-only architect (produced nothing traceable), the
  rendered-pages reader (now lint), and consensus panels of identically-briefed
  reviewers — four reviewers given one brief are one sample reported four times.

## The method's own blind spot

This is a consistency oracle, not a ground-truth oracle. It finds a claim that
disagrees with a table. It is structurally blind to an error that is wrong
everywhere and therefore contradicts nothing — a bad parse, a category dropped
in extraction, a register that omits a class of actor entirely. The only
omission finding in four rounds came from the one reviewer with outside domain
experience, and that was casting luck. Two roles are added to cover it: one
**unrestricted** reviewer who re-derives published numbers from raw sources, and
one whose only job is naming what is not measured.
