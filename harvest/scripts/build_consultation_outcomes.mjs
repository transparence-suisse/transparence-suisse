// What happened after the consultation?
//
// Fedlex records, for many consultations, the legal act the proposal fed into
// (jolux:foreseenImpactToLegalResource). That link is an outcome marker: a
// consultation carrying one led somewhere in the legal corpus; a consultation
// carrying none, years after it closed, did not — at least not traceably.
//
// This is the pre-parliamentary counterpart to "where business goes to die",
// and unlike the parliamentary version (BusinessStatus is a constant, so that
// question is unanswerable there) this one has real signal.
//
// STRONG CAVEAT, applied throughout: a missing link is missing DATA as much as
// a missing outcome. Fedlex's linkage is incomplete, so the honest reading is
// "not traceable to an act", never "was killed".
import { readFileSync, writeFileSync } from 'node:fs';

const cons = JSON.parse(readFileSync('public/data/consultations.json', 'utf8'));
const withDates = cons.filter((c) => c.start && c.end);
const pct = (n, d) => (d ? +(100 * n / d).toFixed(1) : null);
const median = (a) => (a.length ? [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)] : null);

// Only consultations old enough that a legislative outcome could plausibly have
// landed: anything that closed in the last two years is still in flight.
const CUTOFF = new Date(Date.now() - 730 * 86400000).toISOString().slice(0, 10);
const settled = withDates.filter((c) => c.end < CUTOFF);
const linked = settled.filter((c) => c.acts.length);
const unlinked = settled.filter((c) => !c.acts.length);

const KIND = (t) => {
  const s = (t || '').toLowerCase();
  if (/\bverordnung|ordonnance|ordinanza/.test(s)) return 'ordinance';
  if (/bundesgesetz|bundesbeschluss|loi f.d.rale|legge federale/.test(s)) return 'statute';
  return 'other';
};

const byKind = {};
for (const c of settled) {
  const k = KIND(c.title_de);
  (byKind[k] ??= { kind: k, settled: 0, traceable_to_an_act: 0 });
  byKind[k].settled++;
  if (c.acts.length) byKind[k].traceable_to_an_act++;
}
const kinds = Object.values(byKind)
  .map((k) => ({ ...k, share_traceable_pct: pct(k.traceable_to_an_act, k.settled) }))
  .sort((a, b) => b.settled - a.settled);

// does a short consultation window go with a different outcome rate?
const MIN_DAYS = 90;
const short = settled.filter((c) => c.duration_days < MIN_DAYS);
const normal = settled.filter((c) => c.duration_days >= MIN_DAYS);

// STRATIFY BY ERA. Traceability climbs steeply over time (about 20% before
// 2005 to about 77% after 2020), which is Fedlex linkage becoming more
// complete, not consultations becoming more successful. Short windows are
// concentrated in the old, poorly-linked years, so the unstratified
// short-versus-normal comparison mostly measures WHEN a consultation happened.
// Within eras the gap is small and inconsistent.
const ERA = (c) => { const y = +c.start.slice(0, 4); return y < 2005 ? 'pre-2005' : y < 2010 ? '2005–2009' : y < 2015 ? '2010–2014' : y < 2020 ? '2015–2019' : '2020+'; };
const eraOrder = ['pre-2005', '2005–2009', '2010–2014', '2015–2019', '2020+'];
const strat = {};
for (const c of settled) {
  const e = ERA(c), w = c.duration_days < MIN_DAYS ? 'short' : 'normal';
  ((strat[e] ??= {})[w] ??= { settled: 0, traceable: 0 });
  strat[e][w].settled++;
  if (c.acts.length) strat[e][w].traceable++;
}
const byEra = eraOrder.filter((e) => strat[e]).map((e) => ({
  era: e,
  short: strat[e].short ? { ...strat[e].short, share_traceable_pct: pct(strat[e].short.traceable, strat[e].short.settled) } : null,
  normal: strat[e].normal ? { ...strat[e].normal, share_traceable_pct: pct(strat[e].normal.traceable, strat[e].normal.settled) } : null,
}));

// per institution, among those with enough volume to mean anything
const byInst = {};
for (const c of settled) {
  for (const i of c.institutions) {
    (byInst[i] ??= { institution: i, settled: 0, traceable: 0 });
    byInst[i].settled++;
    if (c.acts.length) byInst[i].traceable++;
  }
}
const institutions = Object.values(byInst)
  .filter((i) => i.settled >= 30)
  .map((i) => ({ ...i, share_traceable_pct: pct(i.traceable, i.settled) }))
  .sort((a, b) => b.share_traceable_pct - a.share_traceable_pct);

const doc = {
  schema: 'evidence-layer/consultation-outcomes@1',
  generated_at: new Date().toISOString(),
  question: 'Which consultations can be traced to a resulting legal act, and which cannot?',
  method: `Consultations whose window closed before ${CUTOFF} (so an outcome had time to land) are split by whether Fedlex records a foreseenImpactToLegalResource link to a legal act.`,
  reproducibility: 'Recomputable from public/data/consultations.json.',
  coverage: {
    consultations_total: cons.length,
    with_a_dated_window: withDates.length,
    settled_before_cutoff: settled.length,
    traceable_to_an_act: linked.length,
    not_traceable: unlinked.length,
    share_traceable_pct: pct(linked.length, settled.length),
  },
  caveats: [
    'A MISSING LINK IS MISSING DATA as much as a missing outcome. Fedlex linkage is incomplete, so "not traceable to an act" must never be read as "was killed" or "failed".',
    'Consultations that closed within the last two years are excluded because an outcome may still be in flight; that cutoff is a judgement, not a legal boundary.',
    'One consultation can feed several acts and one act can absorb several consultations, so links are not one-to-one.',
    'Instrument classification is keyword-based on titles; roughly a third of titles match neither "Verordnung" nor "Bundesgesetz" and are reported as "other".',
    'Traceability rises sharply over the period (about 20% before 2005 to about 77% after 2020). That is the linkage data improving, NOT consultations becoming more successful, so any comparison across groups must be stratified by era.',
  ],
  by_instrument: kinds,
  window_length_finding: 'Unstratified, consultations with a short window look markedly less traceable (about 47% against 58%). MOST OF THAT GAP IS TIME, NOT WINDOW LENGTH: Fedlex linkage improves steeply across the period and short windows cluster in the early, poorly-linked years. Within eras the difference shrinks to roughly 0-6 percentage points, consistently in the same direction but small. Cite the stratified table, not the headline pair.',
  by_era_and_window: byEra,
  by_window_length: [
    { window: `below the ${MIN_DAYS}-day statutory minimum`, settled: short.length, traceable: short.filter((c) => c.acts.length).length, share_traceable_pct: pct(short.filter((c) => c.acts.length).length, short.length) },
    { window: `${MIN_DAYS} days or more`, settled: normal.length, traceable: normal.filter((c) => c.acts.length).length, share_traceable_pct: pct(normal.filter((c) => c.acts.length).length, normal.length) },
  ],
  by_institution: institutions,
  median_window_days: { traceable: median(linked.map((c) => c.duration_days).filter(Boolean)), not_traceable: median(unlinked.map((c) => c.duration_days).filter(Boolean)) },
};
writeFileSync('public/data/consultation_outcomes.json', JSON.stringify(doc, null, 1));
console.log(`settled consultations (closed before ${CUTOFF}): ${settled.length}`);
console.log(`  traceable to a legal act: ${linked.length} (${doc.coverage.share_traceable_pct}%) · not traceable: ${unlinked.length}`);
console.log('by instrument:');
for (const k of kinds) console.log(`  ${k.kind.padEnd(10)} ${String(k.traceable_to_an_act).padStart(4)}/${String(k.settled).padEnd(5)} = ${k.share_traceable_pct}%`);
console.log('by era and window length (the unstratified comparison is confounded):');
for (const e of byEra) console.log(`  ${e.era.padEnd(10)} short ${String(e.short?.share_traceable_pct ?? '—').padStart(5)}%  normal ${String(e.normal?.share_traceable_pct ?? '—').padStart(5)}%`);
console.log('institutions most/least often traceable:');
for (const i of institutions.slice(0, 3)) console.log(`  ${i.share_traceable_pct}%  ${i.institution.slice(0, 52)} (n=${i.settled})`);
for (const i of institutions.slice(-3)) console.log(`  ${i.share_traceable_pct}%  ${i.institution.slice(0, 52)} (n=${i.settled})`);
