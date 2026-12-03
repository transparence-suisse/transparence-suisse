# ADR-0012 — The occupancy index: what was withdrawn, and what was wrongly withdrawn with it

Status: ACCEPTED · revised 2026-09-11 after dissent was partially upheld

> This record has itself been corrected. The first version gated the index for
> two different reasons and did not separate them, and a dissenter showed the
> reason that actually drove the decision was never tested. Both versions are
> described below, because how a decision was made wrong matters as much as the
> decision.

## What was built

An index of ~14,000 organisations scored by how many of ten "stages" of the
Swiss legislative process each is recorded at, published as ~187 named leads
above a three-stage threshold. It was the project's answer to the question that
matters most: *how do we find cases nobody has written up yet?*

## What was found wrong — the part that holds

An unrestricted audit re-derived the index from source and found defects that
are not in dispute:

- **At least 24 of 196 published rows fused legally distinct bodies.** *Pro Life*
  was merged with *Swiss Life AG* and published carrying Swiss Life's political
  donations — Pro Life has zero rows in the finance register, Swiss Life has
  eighteen. *Kanton Zürich* fused the canton with five cantonal party sections.
  *SVP Zollikofen* fused a local party section with SQS.
- **Three of the ten stages read one register.** `declared_interest`,
  `paid_mandate` and `advisory_body` all derive from `person_interest.json`;
  `advisory_bodies.json` names `PersonInterest` as its only source. 23 rows
  cleared the threshold on a single declaration.
- **Two stages barely existed.** The consultation stage read 60 organisations out
  of 6,243. `wording_in_enacted_law` appeared on no qualifying row at all.
- **The headline was a property of a constant** — 187 leads became 101, 64, 22
  or 14,159 depending on one matching threshold.

Attributing one organisation's conduct to another is the precise harm this
project's own name-matching module was written to prevent. That alone justifies
withholding names, and it is the reason the gate stands.

## What was wrongly withdrawn with it — the correction

The first version of this record also said: *"fixing every defect above yields a
correct index of register presence, which is still not a measure of influence"*,
and gated the **measure** as well as the names.

That reasoning came from two reviewers who **never saw the data**. A dissenter
made the point that decides it: an argument requiring no contact with the
artefact was not discovered by reviewing the artefact — it was brought to it, and
would have been equally available before the index existed. Imposing a gate
instead of running the test is itself evidence the size critique was not really
the objection.

**So the test was run.** Regressing stage-count on a non-circular size proxy —
how often a body appears anywhere across the source registers — gives
**R² = 0.207**. Size explains 21% of stage-count; **79% is residual.** The
claim "it measures organisational size" was asserted and is not supported by the
only test anyone has run.

The residual view also surfaces what the raw ranking could not: *Spitex Schweiz*
at 6 stages on 9 mentions, a cantonal trade association at 5 stages on 4
mentions, against *FDP.Die Liberalen* at 3 stages on 252. Small footprint, wide
reach — the anomaly class a practitioner reviewer had asked for.

Honest limits on that test: it runs on the 193 qualifying rows, so range
restriction understates the true relationship, and "mentions across these
registers" is a weak size proxy partly made of the same material the index
counts. A real size control needs an external measure Swiss registers do not
contain.

## The decision, as it now stands

**Names are gated. The measure is not.**

The gate is on entity resolution, which is a verifiable engineering problem — not
on the concept, which was gated on an untested premise.

**What lifts the gate:**

1. Every merge in the published set verified against source, and the
   `beforeAddress` defect in `orgmatch.mjs` fixed — it discards a trailing
   `", Sektion Basel"` as a postal address before the canton guard is consulted.
2. Stages proven independent: one register may contribute one stage.
3. The consultation stage reading its whole source.
4. Publication as **residuals**, not levels, so the output surfaces the
   unexpected rather than the unavoidable.

## What this cost, and what it bought

This is the sixth headline retired under review, and the first caught by
hand-checking output against source — the method ADR-0010 had named as the loop's
blind spot. Every automated check passed. 154 tests passed. The calibration
passed. The error was visible only by opening the rows and reading them against
the registers.

**Standing consequence:** no index that names organisations is published from
this project without a hand-audit of a random sample against source, by someone
who did not build it.

**Second standing consequence, from the correction to this record:** a reviewer
argument that requires no contact with the artefact is a hypothesis, not a
finding. Test it before acting on it. Four reviewers agreeing does not change
that — three of the four here had never seen the data.
