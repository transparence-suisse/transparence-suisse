// Structural x-ray of the consultation phase — the arena where Swiss decisions
// are actually settled. No individual is named here and none needs to be: these
// are properties of the machine, not of any person.
//
// Legal frame (VlG Art. 7): a consultation period is normally at least three
// months. It may be shortened where a matter is urgent (Abs. 3), and it must be
// extended appropriately when it falls across holiday periods (Abs. 4). A short
// window structurally favours actors who keep legal capacity on retainer and
// excludes everyone who does not — so the distribution of windows is itself a
// measure of who the process is built for.
import { readFileSync, writeFileSync } from 'node:fs';

const cons = JSON.parse(readFileSync('public/data/consultations.json', 'utf8'));
const dated = cons.filter((c) => c.duration_days > 0 && c.duration_days < 400);
const MIN_DAYS = 90;                    // three months

const pct = (n, d) => +(100 * n / d).toFixed(1);
const median = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];

// --- holiday overlap: days of the window falling in July/August or 20 Dec-6 Jan
function holidayDays(startISO, endISO) {
  let n = 0;
  for (let t = Date.parse(startISO); t <= Date.parse(endISO); t += 86400000) {
    const d = new Date(t), m = d.getUTCMonth(), day = d.getUTCDate();
    if (m === 6 || m === 7) n++;                        // July, August
    else if ((m === 11 && day >= 20) || (m === 0 && day <= 6)) n++;
  }
  return n;
}

const rows = dated.map((c) => {
  const hol = holidayDays(c.start, c.end);
  return { ...c, holiday_days: hol, effective_days: c.duration_days - hol };
});

const short = rows.filter((r) => r.duration_days < MIN_DAYS);
const effShort = rows.filter((r) => r.effective_days < MIN_DAYS);

// --- trend by period (are windows tightening over time?)
const byEra = {};
for (const r of rows) {
  const y = +r.start.slice(0, 4);
  const era = y < 2000 ? 'pre-2000' : y < 2005 ? '2000–2004' : y < 2010 ? '2005–2009'
    : y < 2015 ? '2010–2014' : y < 2020 ? '2015–2019' : '2020–2026';
  (byEra[era] ??= []).push(r);
}
const trend = Object.entries(byEra).sort().map(([era, rs]) => ({
  era, consultations: rs.length,
  median_days: median(rs.map((r) => r.duration_days)),
  below_statutory_minimum_pct: pct(rs.filter((r) => r.duration_days < MIN_DAYS).length, rs.length),
}));

// --- by institution in charge (only those with enough volume to be meaningful)
const byInst = {};
for (const r of rows) for (const i of r.institutions) (byInst[i] ??= []).push(r);
const institutions = Object.entries(byInst)
  .filter(([, rs]) => rs.length >= 25)
  .map(([name, rs]) => ({
    institution: name, consultations: rs.length,
    median_days: median(rs.map((r) => r.duration_days)),
    below_statutory_minimum_pct: pct(rs.filter((r) => r.duration_days < MIN_DAYS).length, rs.length),
  }))
  .sort((a, b) => b.below_statutory_minimum_pct - a.below_statutory_minimum_pct);

// --- ordinance vs statute: the "second bite"
// Parliament passes a statute in public; the administration then writes the
// ordinance that decides what it actually means, and consults on that
// separately. The ordinance stage is where an interest that lost the visible
// fight can still win, and it draws far less attention. If ordinance
// consultations are systematically shorter, the stage that matters most for
// technical detail is also the one hardest for outsiders to participate in.
const KIND = (t) => {
  const s = (t || '').toLowerCase();
  if (/\bverordnung|ordonnance|ordinanza/.test(s)) return 'ordinance';
  if (/bundesgesetz|bundesbeschluss|loi f.d.rale|legge federale/.test(s)) return 'statute';
  return 'other';
};
const byKind = {};
for (const r of rows) (byKind[KIND(r.title_de)] ??= []).push(r);
const kinds = Object.entries(byKind).map(([kind, rs]) => ({
  kind, consultations: rs.length,
  median_days: median(rs.map((r) => r.duration_days)),
  below_statutory_minimum_pct: pct(rs.filter((r) => r.duration_days < MIN_DAYS).length, rs.length),
  below_after_holiday_adjustment_pct: pct(rs.filter((r) => r.effective_days < MIN_DAYS).length, rs.length),
})).sort((a, b) => b.consultations - a.consultations);

// same comparison restricted to the recent era, where practice is current
const recent = rows.filter((r) => r.start >= '2015-01-01');
const recentByKind = {};
for (const r of recent) (recentByKind[KIND(r.title_de)] ??= []).push(r);
const kindsRecent = Object.entries(recentByKind).map(([kind, rs]) => ({
  kind, consultations: rs.length,
  median_days: median(rs.map((r) => r.duration_days)),
  below_statutory_minimum_pct: pct(rs.filter((r) => r.duration_days < MIN_DAYS).length, rs.length),
})).sort((a, b) => b.consultations - a.consultations);

const doc = {
  schema: 'evidence-layer/consultation-structure@1',
  generated_at: new Date().toISOString(),
  question: 'How open is the phase in which Swiss policy is actually decided?',
  reproducibility: 'Recomputable from public/data/consultations.json, harvested from the Fedlex SPARQL endpoint by scripts/fetch_consultations.mjs. No sampling, no seed, no model in the loop.',
  legal_frame: 'VlG Art. 7: consultation periods are normally at least three months; shortening is permitted where a matter is urgent, and periods spanning holidays must be extended appropriately.',
  coverage: {
    consultations_total: cons.length,
    with_dated_window: dated.length,
    linked_to_a_resulting_act: cons.filter((c) => c.acts.length).length,
    span: [rows.reduce((a, r) => (r.start < a ? r.start : a), '9999'), rows.reduce((a, r) => (r.start > a ? r.start : a), '0000')],
  },
  findings: {
    median_window_days: median(rows.map((r) => r.duration_days)),
    below_statutory_minimum: { n: short.length, pct: pct(short.length, rows.length) },
    under_60_days: { n: rows.filter((r) => r.duration_days < 60).length, pct: pct(rows.filter((r) => r.duration_days < 60).length, rows.length) },
    under_30_days: { n: rows.filter((r) => r.duration_days < 30).length, pct: pct(rows.filter((r) => r.duration_days < 30).length, rows.length) },
    below_minimum_after_holiday_adjustment: { n: effShort.length, pct: pct(effShort.length, rows.length) },
    trend_by_era: trend,
    by_institution: institutions,
    ordinance_vs_statute: kinds,
    ordinance_vs_statute_since_2015: kindsRecent,
  },
  caveats: [
    'Shortened windows are lawful where a matter is urgent (VlG Art. 7 Abs. 3); this measures how often it happens, NOT whether any individual case was justified.',
    'Dates come from the sub-task window recorded in Fedlex; formal extensions may not always be reflected.',
    'Some records may be Anhörungen rather than Vernehmlassungen proper, which are not bound by the same minimum.',
    'The holiday adjustment is our own construction (July/August plus 20 Dec-6 Jan) and approximates, but is not, the statutory extension rule.',
    'Institution attribution uses the body recorded as in charge of the sub-task; large aggregates such as "Bundesrat" cover many originating offices.',
    'Ordinance/statute classification is keyword-based on the consultation title ("Verordnung" vs "Bundesgesetz"); titles covering a package of both fall into whichever keyword appears, and roughly a third of titles match neither and are reported as "other".',
    'A shorter ordinance window is not by itself improper — many ordinance revisions are narrow and technical. What the comparison shows is that the stage deciding what a statute means in practice is consistently the harder one to take part in.',
  ],
  source: 'https://fedlex.data.admin.ch/sparqlendpoint',
};

writeFileSync('public/data/consultation_structure.json', JSON.stringify(doc, null, 1));
const f = doc.findings;
console.log(`consultations analysed: ${rows.length} (${doc.coverage.span[0]} – ${doc.coverage.span[1]})`);
console.log(`median window: ${f.median_window_days} days`);
console.log(`below the 3-month statutory minimum: ${f.below_statutory_minimum.n} (${f.below_statutory_minimum.pct}%)`);
console.log(`  under 60 days: ${f.under_60_days.n} · under 30 days: ${f.under_30_days.n}`);
console.log(`below minimum once holiday overlap is removed: ${f.below_minimum_after_holiday_adjustment.n} (${f.below_minimum_after_holiday_adjustment.pct}%)`);
console.log('\ntrend:');
for (const t of f.trend_by_era) console.log(`  ${t.era}: n=${t.consultations} median ${t.median_days}d · ${t.below_statutory_minimum_pct}% below minimum`);
console.log('\nordinance vs statute (all years):');
for (const k of kinds) console.log(`  ${k.kind.padEnd(10)} n=${String(k.consultations).padStart(4)} median ${String(k.median_days).padStart(3)}d · ${k.below_statutory_minimum_pct}% below minimum · ${k.below_after_holiday_adjustment_pct}% after holiday adjustment`);
console.log('ordinance vs statute (2015 onward):');
for (const k of kindsRecent) console.log(`  ${k.kind.padEnd(10)} n=${String(k.consultations).padStart(4)} median ${String(k.median_days).padStart(3)}d · ${k.below_statutory_minimum_pct}% below minimum`);
console.log('\ninstitutions running short windows most often:');
for (const i of f.by_institution.slice(0, 6)) console.log(`  ${i.institution.slice(0, 44).padEnd(46)} n=${String(i.consultations).padStart(4)} median ${String(i.median_days).padStart(3)}d · ${i.below_statutory_minimum_pct}%`);
