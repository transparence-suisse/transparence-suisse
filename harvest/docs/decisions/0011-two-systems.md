# ADR-0011 — Two systems, one boundary, and a build that runs

Status: ACCEPTED · 2026-09-10

## The problem this fixes

This project was always two things and was never built as two. Thirty scripts
wrote into one directory and every page read whatever it liked. A statistical
verdict could sit on a page beside a record and look like the same kind of
object — and it did. Five flagship findings shipped that way before adversarial
review retired every one of them.

There was also no way to rebuild it. Thirty npm scripts, no declared order, no
entry point. For a project whose entire claim is that its findings are
reproducible from published data, that was the worst open item on the list.

## The two systems

**System one — the record.** Published facts with provenance. It assembles,
joins and timestamps. It selects nothing and concludes nothing. A record is what
a reader could have got from the state themselves, plus what the state
overwrites and we kept — the nine years of building-pass history reconstructed
from the Internet Archive is a record, even though no Swiss authority holds it.
44 files.

**System two — the watchdog.** Reads *only* system one. It matches against
documented technique, ranks by corroboration across registers, and compares over
time. Every output is a question with named evidence. 24 files, of which
`leads.json` is the one a journalist actually reads.

The direction of the arrow is the whole point: system two may never reach past
system one to a source. If it did, its claims could not be reproduced from
published data and a reader could not check them.

## What system two is not

It computes no p-value and reports no rate.

Every statistical flagship this project built was retired in review, all of them
for one reason: **a register that records STANDING cannot answer a question
about CONDUCT.** Asked how unusual something is, it returns how common that
standing is. Declaring an interest is standing. Sitting on a committee is
standing. Belonging to a parliamentary group is standing — and 82% of member
pairs share one. Those files stay published, as reference and as refutations,
and none of them is a lead.

The three generators that replace them are each validated a different way:

| Generator | What it asks | How it is validated |
|---|---|---|
| **Precedent** | Does this match a technique Swiss journalists proved? | Recall against documented cases (the figure first given here was retracted; see the corrections log) |
| **Occupancy** | Which body stands in the most stages at once? | Calibration — the documented cases rank at the top, and the threshold is taken from the weakest of them |
| **Change** | What moved since the last run? | Construction — a diff claims an event, not a rate, so it has no base rate to die to |

## The lead contract

A lead is not published unless it answers four questions. The build throws if
one is missing.

1. **Which condition** of ADR-0009 it speaks to — and **whose** condition that
   is. Two are Switzerland's own commitments; *Reciprocal* is this project's
   premise and must never be dressed as the country's.
2. **Its evidence** — the record rows behind it, each linkable.
3. **Its retrieval path** — how many registers, how many joins on spelled names,
   whether an FOI request or payment was needed. This does double duty: a body
   visible only by joining five registers is itself evidence that the visibility
   condition is unmet.
4. **What would explain it innocently.**

The fourth is the one this project learned the hard way. The parliamentary-group
finding it nearly published died on exactly that omission — 84% of all groups
have an outside-run secretariat, and the claim never said so.

## The boundary is checked, not documented

`scripts/lib/layers.mjs` declares the layer of every published file, and tests
enforce:

- every published file is classified;
- no record file carries a verdict field (`significant`, `p_value`,
  `bonferroni_alpha`, `risk_score`) — checked on keys, so a caveat explaining
  why something is *not* significant still reads as a record;
- system two makes no network call;
- every lead satisfies all four contract fields, with a real innocent
  explanation rather than a token one;
- `leads.json` contains no p-value anywhere.

Each resource also records **whether a reader can reproduce it**. Eleven files
cannot, because they derive from harvested caches too large to publish. That is
a real limit on ADR-0003, and it is now named per file rather than left to be
discovered.

## The build

```
npm run build:plan    # the dependency-ordered plan, nothing executed
npm run build:all     # derive everything offline from published data, then bake
npm run harvest:all   # the same, preceded by the network-bound fetches
```

The order is **derived, not maintained**. Each script is read, the data files it
reads and writes are extracted, and the scripts are topologically sorted on that
graph — so a new script slots itself in and the order cannot rot. Comments are
stripped before extraction: the first run of this reported a dependency cycle
between two scripts that existed only in a sentence of prose, and a build order
derived from documentation is not a build order.

Harvest and derivation are separate phases on purpose. Derivation is offline and
deterministic; it is the phase a reader can run.
