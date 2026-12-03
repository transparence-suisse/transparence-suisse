# ADR-0007 — Influence pathways replace vote analysis as the evidence base

Status: accepted · 2026-09-09

## Context

The observatory was built to detect lobbying influence in National Council
roll-call votes. It does not work, and we established why with four independent
lines of evidence rather than one:

1. **Variance accounting.** 97.9% of individual votes in the current term are
   predicted by faction membership alone. Roughly 2% of variance remains for
   every non-party factor combined — conviction, constituency, interest ties —
   and that residual has HALVED since 2003 as party discipline tightened.
2. **A corrected bloc test.** The two flagship findings were artefacts. The
   tied group was never intersected with the vote matrix, so Council of States
   members — whose per-member votes Switzerland does not publish at all — and
   members sworn in after the analysed bills were counted in claims about how
   groups voted. Excluding them moved p from 0.0063 to 0.64 (Verkehr) and
   0.0073 to 0.11 (Landwirtschaft). Every voting-bloc finding is now null.
3. **A better instrument, tried and failed.** Testing defection on contested
   votes — where variance actually exists, with party controlled by
   construction — gave a 3.4pp effect that collapsed outside a single
   mega-sector (p=0.29) and reversed sign under a stricter threshold.
4. **An adversarial review** reproduced (2) independently by leave-one-out.

The conclusion is not that Swiss lobbying is harmless. It is that the floor
vote RATIFIES a decision taken earlier, so it is the wrong place to look.

## Decision

The evidence base moves upstream, to the stages where decisions are actually
made and where influence leaves a documentary trail:

- **the pre-parliamentary phase** — every federal consultation since 1992, the
  documents attached to each, who was invited under VlG Art. 4 Abs. 3, and who
  actually submitted a position
- **access** — the Art. 69 ParlG building-pass register, the only formal record
  of lobby access Switzerland has, including nine years reconstructed from the
  Internet Archive because the official file overwrites itself
- **structure** — committee composition against the OFFICIAL register of
  interests, and rapporteur assignments
- **delegation** — where binding law hands rule-making to private standards
  bodies

The 4.4M-record vote archive is KEPT, as infrastructure and as a join table,
and published as a public good. It is no longer the evidence.

## Consequences

- The register's voting findings are null and stay published as such. "We
  searched 4.4 million votes with a hardened null and found no lobby signal
  beyond party discipline" is a real, defensible contribution, and it is the
  justification for this pivot.
- Ties come from the official parliamentary register (932 paid declarations)
  rather than a scraped source in which only 3% of rows carried a paid flag and
  the same role appeared both paid and unpaid. On the official data, transport
  committee enrichment reaches p=0.0004 and becomes the first result in this
  project's history to survive multiple-testing correction.
- Searches that come back EMPTY are published with the same prominence as
  results. Four are already published: the vote null, the Art. 11 disclosure
  test, drafting provenance in document metadata, and business outcomes.
- Naming discipline is unchanged and now matters more: named individuals only
  for factual roles both public registers state, with right of reply. Aggregate
  and structural work carries ordinary research standards and needs no naming.

## Alternatives rejected

- **Keep refining the vote statistics.** Four independent lines say the signal
  is not there; more sophistication on the same data is how the earlier
  artefacts were produced in the first place.
- **Undeclared-mandate detection.** Lobbywatch does this well, with journalistic
  verification and a right-of-reply process a solo project cannot match. We
  built the SHAB harvester to hand over rather than to compete.
- **Voting analytics as a product.** smartmonitor.ch publishes cohesion,
  attendance and win rates already, free and more current than we could be.
