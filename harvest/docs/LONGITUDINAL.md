# Longitudinal insights — six terms of roll-call votes (2003–2026)

Computed 2026-07-14 from the published data package (4,396,470 records, 24,175
votes, seed 20260601, era-correct faction labels). Machine-readable results:
`public/data/longitudinal.json`. Analyses were pre-registered against genres
with published precedents; each entry below states replication status.

## 1. The discipline ratchet (new quantification of a known trend)
Every faction's Rice cohesion rose across the six terms, without exception:
SVP 0.855 → 0.952, SP 0.959 → 0.990, FDP 0.869 → 0.937, Mitte 0.840 → 0.908.
Ranking replicates the literature exactly (left factions most unified; FDP and
Mitte least — Schwarz 1996–2005; Traber/Hug/Sciarini 2014). The uniform ~20-year
upward ratchet across ALL factions is the new, publishable quantification.

## 2. Polarization, measured directly (replicates + extends)
SVP–SP faction-majority agreement fell from 0.391 (term 47) to 0.145 (term 52);
SVP–Greens from 0.361 to 0.148. The gap more than doubled in 20 years.
SVP's agreement with FDP (~0.62–0.76) and Mitte (~0.55–0.68) held roughly
stable: polarization is specifically a left–right-bloc phenomenon, not general
fragmentation.

## 3. Mitte is the permanent majority-maker (novel, robust)
Winning-side share per term: Mitte 0.859–0.928 — the highest in EVERY term,
ahead of FDP (0.82–0.88). The SVP, largest party throughout, was on the winning
side only 0.54–0.68 of the time and trending down. Twenty years of data say the
median legislator of Switzerland sits in the Mitte faction.

## 4. Participation rose dramatically under transparency (novel here)
Median participation rose monotonically: 0.80 (term 47, partial coverage) →
0.89 → 0.93 → 0.96 → 0.97 → 0.98. Attendance improved in every single term
since full electronic publication of votes began (Winter 2007). Consistent
with a visibility/accountability mechanism; coverage caveat for term 47.

## 5. No election-year unity spike in the published-votes era (honest null)
The literature (Traber/Hug/Sciarini) found election-year unity effects,
strongest for the SVP, on REQUESTED roll calls before universal publication.
On 2007–2026 data the SVP effect is small and sign-inconsistent
(+0.1pp…+0.8pp in three terms, −1.3pp/−1.5pp in two). Interpretation
consistent with their mechanism: once every vote is visible, the electoral
cycle stops modulating discipline. A null worth stating publicly.

## 6. The most faction-splitting sectors are exactly where the tie-blocs live (arc)
Sector split scores (1 − mean within-faction Rice): Landwirtschaft 0.115,
Umwelt 0.105, Kultur 0.089, Verkehr 0.085, Energie 0.072. Replicates the
literature's Verkehr/Umwelt/Energie list and adds Landwirtschaft at #1.
Meta-insight: the register's two significant tie-vote blocs (Verkehr,
Landwirtschaft) sit precisely in the sectors where factions fracture most —
cross-party paid-tie alignment has the most room exactly where party
discipline is weakest. This is the observatory's core arc in one sentence.

## 7. Two different bloc histories (replication test, divergent)
Current bloc members active in earlier terms, dossier-clustered cohesion vs
faction-expected baseline:
- **Verkehr**: no excess in terms 50 (−0.002, 3 members) or 51 (−0.002, 6
  members) — the above-null cohesion appears ONLY in the current term. The
  bloc's alignment is recent, not a stable trait of these individuals.
- **Landwirtschaft**: +0.029 excess already in term 51 (4 members) — the
  alignment predates the current term.
Caveats: few members active historically; tie onset dates unknown; baseline is
analytic faction-expected agreement, not a per-row permutation (stated in the
JSON). Read as leads, not positives.

## Sources
- Votes: https://www.parlament.ch/de/ratsbetrieb/abstimmungen
- Factions: parlament.ch OData MemberParlGroupHistory
- Ties: https://lobbywatch.ch (CC-BY-SA)
- Traber/Hug/Sciarini, *Party Unity in the Swiss Parliament: The Electoral
  Connection*, J. Legislative Studies 20(2), 2014
- Schwarz, *Fraktionsgeschlossenheit im schweizerischen Nationalrat 1996–2005*
- NZZ, *Wo und wann sich Fraktionen intern reiben* (faction splits by topic)

## Not yet computed (needs more data)
- Historical committee capture (MemberCommitteeHistory exists in the API — fetch pending)
- Tie-onset dating (Lobbywatch history / archive.org snapshots)

---

# Addendum 2026-07-14: capture history, pivotal votes, extended replication

## 8. Committee over-representation — real, but NOT a "ramp"
**Correction (2026-09-09): an earlier version of this section claimed a
dramatic "0/24 → 15/25 recruitment ramp" on the economics committee WAK-N.
That framing was wrong — it was survivorship.** Only MPs still serving today
have a current tie record, so the chamber-wide tied share mechanically climbs
across terms (1.3% → 2.7% → 8.8% → 14.9% → 26.1% → 34.9%). The raw committee
counts climb with it and mean nothing on their own.

What survives is the **enrichment ratio** (committee share ÷ chamber share),
which is roughly flat, not ramping:
- WAK-N (Wirtschaft): —, 1.42×, —, 1.61×, 1.84× (p=0.0106), 1.72× (p=0.0058)
- KVF-N (Verkehr): —, 9.5×, 3.04×, 2.91×, 4.36× (p=0.007) — consistently the
  strongest enrichment, significant only recently because the counts are tiny.

Honest claim: MPs holding paid ties in a sector are persistently ~1.6–1.8×
(WAK-N) and ~3–4× (KVF-N) over-represented on that sector's committee,
in the terms where the test has power. There is no evidence here of the
concentration *increasing* over time. Early-term nulls are low power, not
evidence of absence.

## 9. RETRACTED — "the SGK health null"

**This section's claim was false and is withdrawn (2026-09-09).** Verification
against our own `mandates.json` × `committee_memberships.json` names a sitting
SGK-N member with a paid Gesundheit mandate (Patrick Hässig, Stadtspital
Zürich), which the `k >= 2` reporting floor had suppressed. Re-running the
committee test against the **official** parliamentary register (932 paid ties,
versus 222 in the scraped source used here) reverses the result entirely:
health-tied members are *over*-represented on the health committees
(SGK-S 2.36×, p=0.045; an SGK-N subcommittee 5.4×, p=0.046).

The "loud absence" was an artefact of a tie source in which only 3% of mandate
rows carry a paid flag. The original text is preserved below for the record.

### Original text (withdrawn)
The health/social-security committee SGK-N has ZERO currently-paid-health-tied
members in every term measured (0/25, 0/25, 0/25, 0/24). The sector the
literature calls the most aggressive recruiter shows no paid-mandate presence
on its own committee — and no durable floor bloc either. Either health-lobby
influence flows through channels this register cannot see (guest badges,
unpaid/advisory roles, staff), or Lobbywatch sector coding assigns insurer
ties elsewhere (e.g. Wirtschaft). Sensitivity of the null to sector coding is
an open task before publishing it.

## 10. Pivotal votes (mechanical counterfactual, current term)
Votes where a cohesive tied bloc sat on the winning side with more members
than the outcome margin (flipping them flips the result):
- Verkehr: 8 of 154 sector votes, narrowest margin 1 (!) — Gütertransportgesetz.
- Landwirtschaft: 2 of 42 (narrowest margin 5, Digiflux reporting duty).
- Wirtschaft: 79 of 233 — but that "bloc" spans 98 MPs (half the chamber), so
  pivotality is near-mechanical; report only with bloc size stated.
No behavioral claim: this is a weight measurement, not an influence proof.

## 11. Extended replication (exploratory)
Gesundheit bloc: +0.10 cohesion excess in the one measurable past term —
opposite signature to its current-term null; a lead, nothing more.
Wirtschaft: −0.016 mean excess across four terms (no trait). Bildung: mixed.

Machine-readable: public/data/capture_history.json, longitudinal.json
(pivotal_votes, bloc_replication with confirmatory/exploratory status).
