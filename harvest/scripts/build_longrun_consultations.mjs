// Sixty-six years of the consultation phase.
//
// Two sources, deliberately kept apart. 1960-1991 comes from the Federal
// Archives metadata database; 1992 onwards from Fedlex. They were compiled by
// different bodies for different purposes and their completeness is not
// comparable, so they are reported as two series with the boundary marked,
// never merged into one line.
//
// What the long view is for: the Consultation Act's three-month minimum dates
// from 2005. Judging the 1970s against it is judging practice by a standard
// that had not been written. The interesting question runs the other way —
// what did practice look like before the rule, and did the rule change it?
import { readFileSync, writeFileSync } from 'node:fs';

const OUT = 'public/data';
const read = (f) => { try { return JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')); } catch { return null; } };
const historic = read('historic_consultations.json');
const modern = read('consultations.json') || [];

const MIN_DAYS = 90;   // VlG Art. 7: three months, in force since 2005
const band = (rows) => {
  const d = rows.map((r) => r.days).filter((x) => x !== null && x >= 0 && x < 1000).sort((a, b) => a - b);
  if (!d.length) return null;
  return {
    consultations: d.length,
    median_days: d[d.length >> 1],
    under_90_days: d.filter((x) => x < MIN_DAYS).length,
    share_under_90: +(d.filter((x) => x < MIN_DAYS).length / d.length).toFixed(3),
  };
};

const rows = [
  ...(historic?.consultations || []).map((c) => ({ year: c.year, days: c.duration_days, source: 'Bundesarchiv' })),
  ...modern.map((c) => ({ year: c.start ? +String(c.start).slice(0, 4) : null, days: c.duration_days ?? null, source: 'Fedlex' })),
].filter((r) => r.year);

const decades = {};
for (const r of rows) {
  const d = `${Math.floor(r.year / 10) * 10}s`;
  (decades[d] ??= { decade: d, sources: new Set(), rows: [] });
  decades[d].sources.add(r.source);
  decades[d].rows.push(r);
}
const series = Object.values(decades).sort((a, b) => a.decade.localeCompare(b.decade)).map((d) => ({
  decade: d.decade,
  source: [...d.sources].sort().join(' + '),
  ...band(d.rows),
  per_year: +(d.rows.length / 10).toFixed(1),
}));

const beforeAct = band(rows.filter((r) => r.year < 2005));
const afterAct = band(rows.filter((r) => r.year >= 2005));

const doc = {
  schema: 'evidence-layer/longrun-consultations@1',
  generated_at: new Date().toISOString(),
  question: 'What did the consultation phase look like before the rule that now governs it?',
  sources: {
    '1960-1991': historic?.source ?? null,
    '1992-present': 'https://fedlex.data.admin.ch/sparqlendpoint',
  },
  coverage: {
    historic_consultations: historic?.coverage?.consultations ?? 0,
    modern_consultations: modern.length,
    span: [Math.min(...rows.map((r) => r.year)), Math.max(...rows.map((r) => r.year))],
  },
  findings: {
    by_decade: series,
    before_and_after_the_act: {
      statutory_minimum_days: MIN_DAYS,
      in_force_since: 2005,
      before_2005: beforeAct,
      from_2005: afterAct,
      reading: 'The three-month minimum did not exist before 2005. The comparison describes how practice changed around the rule; it does not accuse the earlier period of breaking a standard that had not been written.',
    },
  },
  caveats: [
    'TWO SOURCES, NOT ONE SERIES. The Federal Archives database and the Fedlex record were compiled by different bodies for different purposes; neither guarantees completeness and the boundary at 1991/1992 is a change of source, not necessarily a change in the world. The per-year counts either side of it should not be compared.',
    'The archive database records 569 consultations across 32 years. Whether that is all of them, or all of those the archive catalogued, is not stated by the source.',
    'Duration is closing date minus opening date, so it counts calendar days including holidays. The holiday-adjusted figure exists only for the modern series, which publishes precise dates.',
    'No participant lists, result reports or documents exist in the historic data, so nothing about who was invited or heard can be extended backwards.',
  ],
};
writeFileSync(`${OUT}/longrun_consultations.json`, JSON.stringify(doc, null, 1));
console.log(`long run: ${rows.length} consultations, ${doc.coverage.span[0]}–${doc.coverage.span[1]}`);
for (const s of series) console.log(`  ${s.decade} ${String(s.consultations ?? 0).padStart(4)} · median ${String(s.median_days ?? '—').padStart(4)} days · under 90: ${s.share_under_90 !== undefined ? (100 * s.share_under_90).toFixed(0) + '%' : '—'}   [${s.source}]`);
console.log(`\nbefore 2005: median ${beforeAct?.median_days} days, ${(100 * beforeAct?.share_under_90).toFixed(0)}% under the (later) minimum`);
console.log(`from 2005  : median ${afterAct?.median_days} days, ${(100 * afterAct?.share_under_90).toFixed(0)}% under the minimum`);
