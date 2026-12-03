# Institutional landscape — who already does what (researched 2026-07)

Purpose: position this project honestly among the institutions already working on
political transparency, so we build the missing layer instead of a worse copy of
an existing one. See chat research 2026-07; update when the landscape shifts.

## The players and their methods

| Institution | What they do | How | What they DON'T do |
|---|---|---|---|
| **Lobbywatch.ch** (CH, association, since 2014) | THE curated database of Swiss MPs' interest ties | Paid young journalists + IT + volunteers; cross-check commercial registers, media, social profiles against official declarations to expose UNDECLARED mandates; journalistic standards; donation-funded; free data export | No statistical vote↔tie analysis; no significance testing |
| **SRF Data** (public broadcaster data desk) | Data-journalism stories on parliament (e.g. 7,000-vote absence analysis; lobby-power shifts using Lobbywatch data: ~95% of MPs economy-tied incl. unpaid; environmental ties 68%→52%) | Open, reproducible methods on GitHub (srfdata.github.io); descriptive counting + narrative | One-off stories, not continuous monitoring; descriptive, not inferential |
| **OpenSecrets** (US, the gold standard) | Money-in-politics infrastructure | Official gov data + their unique added value: industry categorization incl. individual donors; public methodology pages for every product; serves journalists | Notes themselves that money↔votes correlation shows best at committee level; even they publish few causal claims |
| **EU Integrity Watch** (Transparency International EU) | Harmonized dashboards: Commission lobby meetings, MEP side incomes, Transparency Register | Aggregation + search/filter/rank UI, monthly updates, for journalists/citizens | Aggregation only — no statistical inference |
| **smartvote/smartmonitor + academia** (APS, Uni Basel, SPSR) | Deep one-off studies (e.g. Uni Basel: interest groups deliberately target young/new MPs on key committees for insider information) | Rigorous academic methods, peer review | Slow, sporadic; no ongoing observatory; results often stay academic |

## The verified gap (our lane)

Nobody runs a **continuous, automated, significance-tested cross-referencing of
interest ties ↔ voting behavior** with published null models and a reproducible
pipeline. Lobbywatch curates ties; parliament publishes votes; SRF tells one-off
stories; academia studies mechanisms years later. The always-on analytical layer
between them does not exist. That — not data collection, not storytelling — is
this project's niche.

## What the research corrects in our assumptions

1. **We do not "beat" anyone.** Lobbywatch has 10+ years of hand-curated
   credibility; SRF has distribution and legal cover; academia has method depth
   (the Uni Basel committee-targeting result is richer than our bloc index).
   Our only unique asset is automation + cadence + self-skeptical statistics.
2. **The institutions are channels, not competitors.** Lobbywatch's own stated
   mission is to simplify and promote media coverage of conflicts of interest —
   they exist to feed journalists. An analytical layer feeds both them and SRF.
3. **Open methodology is the entry ticket.** OpenSecrets publishes a methodology
   page per product; SRF publishes reproducible analyses on GitHub. Our
   METHODOLOGY.md + seeded tests match the institutional standard — keep that bar.
4. **Killing false findings is the credibility asset.** One-off analyses can't
   cheaply re-run; our pipeline re-runs weekly and today demonstrated it kills
   its own false positives (Verkehr/Wirtschaft died under a party-matched null;
   Gesundheit survived but was auto-capped by Bonferroni as a replication lead).
5. **Committee-level analysis is where the field expects signal** (OpenSecrets'
   own guidance + Uni Basel's targeting result) — prioritize committee-based
   finding types in #5 over more sector blocs.

## Implications for the roadmap

- Keep consuming Lobbywatch's export with attribution — never re-collect.
- Product identity: **self-skeptical statistical observatory** on a cadence,
  publishing reproducible findings + methodology for intermediaries.
- Next finding types: committee-centric (who sits where vs. what passes there),
  and the pre-registered out-of-sample replication of the Gesundheit lead on the
  next session's votes.
