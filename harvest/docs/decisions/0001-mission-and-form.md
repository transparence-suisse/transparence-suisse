# ADR-0001 — Mission and product form

**Status:** Accepted · **Date:** 2026-06 · **Branch:** `redesign/evidence-layer`

## Decision

The mission is: **a tool for the world and its researchers to find verifiable
insights that can be published — pressure on powerful actors to be more
transparent and to act on behalf of the people, not the elite.**

This resolves the long-open "form" fork (mass-consumer dashboard vs.
journalist/researcher instrument vs. infrastructure) decisively toward the
**researcher/journalist evidence instrument**.

## Why

The currency of this mission is a **citable finding**. A finding is only worth
publishing if it is (a) traceable to primary source, (b) reproducible, (c)
defensible (evidence and outliers, not verdicts), and (d) novel. A glossy
browse-everything SPA optimizes for none of these and maximizes the two biggest
risks (defamation exposure, redundancy with Lobbywatch).

Synthesised from 125 simulated-user/critic perspectives, whose strongest
convergences were: delete composite scores; every claim must carry provenance;
the named individual is a stakeholder with rights; the "conflict" frame is wrong
for a militia parliament where outside mandates are the norm — the signal is
*outliers and disclosure gaps*, not ties-as-guilt.

## Consequences

- The **dataset is the product**; any UI is a thin renderer over it.
- Optimise every output for: verifiability, reproducibility, defensible framing.
- Out of scope: engagement mechanics, real-time "alerts", a mass-public funnel.
- The existing polished SPA is preserved on `improve/v2`; this branch builds the
  evidence layer additively before anything is deleted (see ADR-0002).
