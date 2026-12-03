// Committee capture across six terms: are members holding PAID interest ties
// (official parliamentary register) over-represented on the National Council
// committee for that sector — not just today, but in each past term they served?
//
// Anachronism stated up front: ties are a present-day snapshot. A past-term
// enrichment means "people who today hold paid sector ties clustered on that
// sector's committee back then" — it cannot say the ties existed then. Read
// persistent enrichment as a recruitment-pipeline signal (interest groups
// recruit sitting committee members — Gava/Varone 2017), not as backdated ties.
//
// Test: exact hypergeometric tail per committee-term (same as findings.json
// capture findings). Terms are NOT independent (members re-seat), so no
// cross-term combination is computed — the series itself is the result.
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';
import { classifyBillCached, hypergeomTail } from './lib/metrics.mjs';

const OUT = 'public/data';
const det = (...p) => { const h = createHash('sha1').update(p.join('|')).digest('hex'); return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`; };
const read = (f) => JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8'));

// OFFICIAL register, not the scraped source. The earlier version of this
// script derived "paid ties" from Lobbywatch, where only 3% of mandate rows
// carry a paid flag and the same role appears both paid and unpaid — so the
// sector sets were a thin, inconsistent slice. The parliamentary register
// carries an explicit Paid boolean on every declaration (932 of 1,980), which
// is 4.2x the coverage and is the legally mandated primary source.
const register = read('person_interest.json');
const stints = read('person_committee_history.json');
const overrides = JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8')).sectors;

// currently-tied members per sector, classified from the declared interest name
const tiedBySector = new Map();
let classifiedTies = 0;
for (const r of register) {
  if (!r.paid) continue;
  const sector = classifyBillCached(r.interest, overrides);
  if (!sector) continue;
  classifiedTies++;
  if (!tiedBySector.has(sector)) tiedBySector.set(sector, new Set());
  tiedBySector.get(sector).add(det('pol', r.person_number));
}
console.log(`official register: ${register.filter((r) => r.paid).length} paid declarations · ${classifiedTies} classified into a sector · ${tiedBySector.size} sectors`);

// term windows (official legislature dates) and midpoints
const TERMS = {
  47: ['2003-12-01', '2007-12-02'], 48: ['2007-12-03', '2011-12-04'],
  49: ['2011-12-05', '2015-11-29'], 50: ['2015-11-30', '2019-12-01'],
  51: ['2019-12-02', '2023-12-03'], 52: ['2023-12-04', '2027-11-28'],
};
const midpoint = ([a, b]) => new Date((new Date(a).getTime() + new Date(b).getTime()) / 2).toISOString().slice(0, 10);

// chamber population per term = distinct National Council voters in the matrix
const votersByTerm = {};
for (const term of Object.keys(TERMS)) {
  const file = +term === 52 ? 'vote_records_full.csv.gz' : `vote_records_p${term}.csv.gz`;
  const lines = gunzipSync(readFileSync(`${OUT}/${file}`)).toString('utf8').split('\n');
  const iPid = lines[0].split(',').indexOf('politician_id');
  const set = new Set();
  for (let i = 1; i < lines.length; i++) {
    if (!lines[i]) continue;
    set.add(lines[i].split(',', iPid + 1)[iPid]);
  }
  votersByTerm[term] = set;
}

// committee composition at each term midpoint (National Council committees only)
// Everyone who still holds a committee seat today. Only they can carry a
// present-day declared tie, so they are the only defensible denominator for a
// test that uses one.
const TODAY = new Date().toISOString().slice(0, 10);
const stillSitting = new Set(stints
  .filter((s) => s.from && s.from <= TODAY && (!s.to || s.to >= TODAY))
  .map((s) => det('pol', s.person_number)));

const capture = {};
const committees = new Map(); // name -> sector
for (const s of stints) {
  if (s.council !== 'Nationalrat') continue;
  if (!committees.has(s.committee)) committees.set(s.committee, classifyBillCached(s.committee, overrides));
}
let tests = 0;
for (const [committee, sector] of committees) {
  if (!sector || !tiedBySector.has(sector)) continue;
  const tiedSet = tiedBySector.get(sector);
  const series = {};
  for (const [term, window] of Object.entries(TERMS)) {
    const mid = midpoint(window);
    const voters = votersByTerm[term];
    // The population must be people who CAN carry the trait. Ties are a
    // present-day snapshot, so a member who left mid-term is a structural zero
    // and including them inflated every ratio and deflated every p. The
    // current-term chamber was published as 218 — the count of everyone who
    // cast a vote, including 18 replaced members — for a 200-seat chamber.
    const eligible = new Set([...voters].filter((pid) => stillSitting.has(pid)));
    const members = [...new Set(stints
      .filter((s) => s.council === 'Nationalrat' && s.committee === committee && s.from && s.from <= mid && (!s.to || s.to >= mid))
      .map((s) => det('pol', s.person_number)))]
      .filter((pid) => eligible.has(pid));
    const n = members.length;
    if (n < 7) continue;
    const N = eligible.size;
    const K = [...tiedSet].filter((pid) => eligible.has(pid)).length;
    const k = members.filter((pid) => tiedSet.has(pid)).length;
    if (K === 0) continue;
    const p = Math.round(hypergeomTail(k, N, K, n) * 1e4) / 1e4;
    tests++;
    series[term] = {
      committee_size: n, tied_on_committee: k, chamber: N, tied_in_chamber: K,
      share_committee: +(k / n).toFixed(3), share_chamber: +(K / N).toFixed(3),
      ratio: K ? +((k / n) / (K / N)).toFixed(2) : null, p,
      significant: p < 0.05 && k >= 2,
      // Three-state, the same discipline findings.json has carried since the
      // "significant" labels were corrected. This file shipped a bare boolean
      // and a bare p-value for months, and two pages rendered them with no
      // correction state at all — so one committee read as "significant" on
      // one page and "0 survive" on another. STATUS is filled in below, once
      // the number of tests is known.
      status: null,
    };
  }
  if (Object.keys(series).length) capture[`${committee} (${sector})`] = series;
}

// The correction threshold depends on how many cells were tested, which is
// only known after the loop. Label every cell now, so no page can render a
// p-value without its verdict.
// ONE family, not two. committee_pipeline asks the same question of the same
// register with a different baseline, and correcting each file against its own
// test count let a cell clear 0.05/42 that does not clear 0.05/(42+173). A
// finding that survives only because the tests were split across two files
// has not survived anything.
let siblingTests = 0;
try {
  siblingTests = JSON.parse(readFileSync(`${OUT}/committee_pipeline.json`, 'utf8'))
    ?.findings?.multiple_testing?.n_room_tests ?? 0;
} catch { siblingTests = 0; }
const FAMILY = tests + siblingTests;
const ALPHA = FAMILY ? 0.05 / FAMILY : null;
for (const series of Object.values(capture)) {
  for (const cell of Object.values(series)) {
    cell.bonferroni_alpha = ALPHA ? +ALPHA.toFixed(5) : null;
    cell.survives_multiple_testing = ALPHA !== null && cell.p < ALPHA && cell.tied_on_committee >= 2;
    cell.status = !cell.significant ? 'not significant'
      : cell.survives_multiple_testing ? 'significant (corrected)'
        : 'lead — uncorrected';
  }
}

const doc = {
  schema: 'evidence-layer/capture-history@2',
  generated_at: new Date().toISOString(),
  method: 'Exact hypergeometric tail: probability that a random committee of the same size drawn from that term\'s National Council voters contains at least as many currently-tied members. Committee composition at term midpoint (MemberCommitteeHistory).',
  n_tests: tests,
  correction_family: { this_file: tests, committee_pipeline: siblingTests, total: FAMILY,
    why: 'Both files test whether members with paid sector ties are over-represented on that sector\'s committee. They are one family of hypotheses and are corrected as one; splitting them let a cell clear a threshold it does not actually clear.' },
  bonferroni_alpha: ALPHA ? +ALPHA.toFixed(5) : null,
  labelling: 'Every cell carries a three-state status. A bare p-value must never be rendered without it: this file previously shipped only a boolean, and two pages showed the same committee as significant while a third said nothing survived correction.',
  caveats: [
    'SURVIVORSHIP: only MPs still in parliament today have a current tie record, so the raw tied-count grows across terms simply because more of a recent term\'s members still serve. Read the RATIO (committee share / chamber share), never the raw counts as a trend — the chamber baseline rises from ~1% to ~35% for exactly this reason.',
    'Ties come from the official parliamentary register and are a present-day snapshot: past-term enrichment reads as a recruitment-pipeline signal, never as backdated ties.',
    'Early terms have very low power (few surviving tied members), so a non-significant early cell is not evidence of absence.',
    'Terms are not independent (members re-seat); no cross-term p-value combination is valid or computed.',
    `${tests} committee-term tests were run: at alpha=0.05 roughly ${Math.round(tests * 0.05)} significant cells are expected by chance — read series persistence, not single cells.`,
    'National Council only (the roll-call matrix defines the chamber population).',
  ],
  sources: {
    committees: 'https://ws.parlament.ch/odata.svc/MemberCommitteeHistory',
    ties: 'https://ws.parlament.ch/odata.svc/PersonInterest (official register of interests)',
  },
  capture,
};
writeFileSync(`${OUT}/capture_history.json`, JSON.stringify(doc, null, 1));
console.log(`wrote ${OUT}/capture_history.json — ${Object.keys(capture).length} committees, ${tests} committee-term tests`);
