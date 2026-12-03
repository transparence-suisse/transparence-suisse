# ADR-0016: Descriptive vote statistics are not scores

Status: accepted (2026-12); the second decision point was reversed on 2026-12-02 (WP28), see Amendment. Builds on ADR-0008.

## Context
ADR-0008 forbids scoring or ranking individuals. The harvest still carried three per-person fields that blurred that line: a per-mandate `impact_rank` (derived from Lobbywatch's `wirksamkeit`), a per-mandate `lobby_influence` (Lobbywatch's organisation rating), and `party_loyalty_score` on each member.

## Decision
- `impact`, `impact_rank` and `lobby_influence` are removed from every person-linked record, and nothing aggregates them per person, per committee or per group any more (`influenceScore` is deleted). Lobbywatch's organisation-level rating may appear only on `organizations.json` as `lobbywatch_lobbyeinfluss`, a third-party field, never our assessment.
- The share of a member's YES/NO votes cast with their parliamentary group is a descriptive statistic of official acts, so it stays, renamed `group_alignment_rate` (0-100) with its denominator `group_alignment_votes`. It is not an influence, loyalty or risk measure.

## Boundary
A figure that counts recorded acts of a named person, with its denominator and no verdict word, is a statistic. A figure that combines inputs under our own weights, or that is named or used to say who matters or who is suspect, is a score. No page may sort, rank or highlight people by `group_alignment_rate`. The rules checker (`no-person-ranking`) enforces the naming side.

## Amendment (2026-12-02, WP28 privacy audit)
`group_alignment_rate`, `group_alignment_votes` and `voting_attendance` are removed from `politicians.json` and from the producer. A per-member figure of this kind hands a reader a league table of named people whatever it is called, which rule 1 forbids. The votes themselves stay in `vote_records` and the vote matrix. The rule `no-person-metrics` fails on keys matching alignment, attendance, loyalty, score, rank or longest_standing on person records.
