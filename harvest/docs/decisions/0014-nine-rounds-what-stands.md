# ADR-0014 — Nine rounds: what stands, what fell, and what the loop cost

Status: ACCEPTED · 2026-09-11

This project has been reviewed nine times by roughly twenty-five independent
reviewers on restricted dossiers. **Every positive headline it produced has been
retired — eight of them.** This record exists so the next person does not have to
reconstruct that from a conversation.

## The eight

| # | Claim | Killed by |
|---|---|---|
| 1 | Vote blocs reveal coordinated influence | 97.9% of votes are explained by party membership |
| 2 | The chamber ratifies, the committee decides | It ratifies the **Fraktion** — practitioner review |
| 3 | Committee capture across six terms | Zero of 24 cells survive correction |
| 4 | Coordinated slates trace to parliamentary groups | 84.2% of *all* groups are outside-run; chance predicted 19.4, observed 19 |
| 5 | One finding survives correction | Corrected against 5 tests while its siblings used 197 |
| 6 | 187 organisations occupy multiple stages | ≥24 rows fused legally distinct bodies |
| 7 | These registers cannot detect capture | 6 of 11 misses were unwritten code, not register gaps |
| 8 | Five things no Swiss register records | Two were false; Switzerland records them |

**The pattern worth naming:** three of the eight failed by asserting **Switzerland
records less than it does** — cantonal campaign finance, Council of States
roll-calls, extra-parliamentary commission rosters. That is this project's
characteristic error, and it points the same way every time: toward a more
dramatic story.

## What stands

- **The archive.** Every federal influence register, assembled and joined,
  including nine years of building-pass history reconstructed from the Internet
  Archive because the state's own PDF overwrites itself. Nobody else holds it.
- **The refutations.** 97.9% / 84.2% / 82% / 0-of-202 — each produced by killing
  a headline, each independently reproduced by an auditor. `slate_attribution.json`
  was re-derived number for number by a reviewer who had not built it.
- **The benchmark, stratified.** Of the 7 documented Swiss cases that name an
  organisation, 4 are re-found. The other 8 entries are 2 imported American
  techniques and 6 Swiss cases naming no body — for which a name-based re-find is
  not defined. Reported as one fraction it was wrong twice: 11/15, then 4/15.
- **Three cited gaps**, fact-checked against Swiss law, labelled *we cite these,
  we did not discover them*.
- **The change-watcher** — a diff claims an event, not a rate, so it has no base
  rate to die to.
- **The retraction ledger** (built 2026-09-11; no separate ADR was written for it; see ADR-0016 for the scoring boundary).

## What the loop cost, and what it is worth

Roughly twenty-five reviewers. The value was not evenly distributed:

- **The unrestricted auditor** — added on ADR-0010's recommendation to cover the
  loop's named blind spot — found the defect that every automated check missed.
  It is the highest-yield role.
- **The dissenter** overturned a consensus twice, and was right both times.
- **The practitioner** was the only role that named things the project was not
  measuring at all.
- **Prose-only consensus panels** produced one opinion reported four times.
- A reviewer **briefed to bias toward deletion** returned a 75% delete list whose
  central criterion was circular. Briefing a reviewer toward an answer produces
  that answer; pair every such brief with its opposite, in the same round.

**The most important structural finding is not about Swiss lobbying at all.** A
positive claim must survive an audit; a null needs none. Under that asymmetry
nulls accumulate for free and a review process converges on publishing nothing,
while every individual review remains locally correct. Eight retirements fit that
shape. The defence is not fewer reviews — it is testing a reviewer's argument
before acting on it, which is how the occupancy index's size critique was found
to be unsupported after it had already been used to gate the work.

## The one forward path

Art. 11 declarations checked against cantonal commercial-register extracts.
n=1, no base rate, no multiple comparisons, checkable by a reader in ten minutes.
603 extract URLs with CHE UIDs are already held; 94 rows survive filtering for
who the duty binds and what counts as a declarable function.

It is gated by ADR-0013's five conditions, and two of them cannot be tested with
the data on disk. **No name is published from it until they can be.**
