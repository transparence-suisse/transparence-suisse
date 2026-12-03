# ADR-0008 — Name organisations; count individuals

Status: accepted · 2026-09-09

## Context

This project keeps arriving at the same decision from different directions, and
has got it wrong at least four times. It deserves to be written down once.

The four occasions:

1. **`politician_risk_scores.json`** — per-member "severity" and
   "high_severity_flags", published as a bulk download, in no manifest, covered
   by no test. Deleted.
2. **`politician_influence.json` and `influence_score` in `politicians.json`** —
   the same thing under a neutral name, surviving in the project's most-read
   table for 250 of 254 members. Deleted, and now blocked by a test.
3. **`network_influence_hubs.json`** — named members labelled *"Lobby hub"*.
   Deleted.
4. **The organisation matcher**, which produced six false pairings out of
   eighteen named cases before it was hardened. A false join is a false
   statement about a person.

And now the political-finance register, which publishes the names of private
individuals who donate above CHF 15,000, and invites us to redistribute them.

## Decision

**Organisations are named. Individuals are named only under the two-register
standard, and never scored.**

Concretely:

- An **organisation** may be named for anything a public register states about
  it. Organisations act politically; naming them is the point of the exercise.
- A **person** may be named only where two public registers state the facts
  outright, the claim describes a factual role rather than a verdict, a hostile
  reader can check it in about ten minutes, and a right of reply is offered.
  This is what the parliamentary-group chairs table does: the group register
  names the chair, the interest register names the paid mandate, and the claim
  is the conjunction.
- **No person is ever ranked or scored.** Not by influence, not by risk, not by
  centrality, not by anomaly count. A score is a verdict with the arithmetic
  showing, and no register issues verdicts.
- **Private individuals are counted, not listed.** Contributions from natural
  persons in the finance register are kept with a stable pseudonym: every
  aggregate stays reproducible, the names stay where the law put them.

## Why the finance register does not change this

The obvious objection is that Art. 76b BPR *requires* publication, so
redistributing is harmless. Two answers.

First, the legislature's judgement was about disclosure at the source — that a
citizen can look up who funded a campaign. It was not a judgement that the
Audit Office's register should be reproduced as a searchable, joinable,
permanently mirrored donor database attached to a lobbying watchdog. Those are
different products with different consequences for the same person.

Second, this project's whole claim to credibility is that it applies one
standard consistently. Having deleted its own per-person scoring three times,
it cannot then publish a list of private citizens with their home municipality
and the sums they gave because a statute made the underlying facts public.

Aggregates lose nothing that matters: the concentration of campaign funding, the
share coming from individuals, the imbalance between sides — all of it survives
pseudonymisation. What does not survive is the ability to look up a neighbour.

## Consequences

- The site names no natural person outside the two-register standard.
- `finance_disclosures.json` pseudonymises natural-person donors and cites the
  official register as the authoritative record.
- Three tests enforce the general rule: retracted filenames are banned by name,
  every published file must be declared in the data package, and no published
  JSON may carry a scoring field.
- This is a deliberate choice in the conservative direction, and it is
  reversible. If the project later decides that major individual political
  financiers are legitimately nameable — and there is a real argument that
  someone giving seven figures to a referendum campaign is a political actor
  rather than a private citizen — that is a decision to make explicitly, with a
  stated threshold and a stated reason, not by default.

## Addendum (2026-12-01): derived files

The withholding applied to badges.json but not to files derived from the registers.
Derived data (badge history, findings, watch digest, parliamentary-group register) now
carries no pass-holder names, secretariat contact names or personal e-mail addresses:
counts (`holders_count`) replace lists, the sponsoring member, employer or hosting
organisation and the e-mail domain stay. A group's contact is a private person; an
e-mail address in the host slot is not an organisation and is recorded as none. The
rule `private-persons` enforces this on harvest/public/data/*.json and the pages.
