// The committee stage: where the text is actually written.
//
// The premise of this project changed once the vote analysis came back null:
// 97.9% of National Council floor votes are predicted by party membership
// alone, so the chamber ratifies decisions taken earlier. Preconsultation is
// the public index of the earlier place — which committee took which business,
// on which day. Committee sessions are closed, produce no published minutes,
// and their amendments carry no author, so this index is the only structural
// handle on the venue that matters.
//
// Three questions, in increasing order of what they cost to answer:
//   1. How much business does the committee stage carry, and is that growing?
//   2. Which dossiers are worked hardest (most sittings), and by whom?
//   3. EXPOSURE: what share of current-term business is pre-deliberated by a
//      committee in which paid ties to that business's own sector are
//      over-represented relative to the chamber?
//
// (3) is deliberately restricted to the current term. The register of
// interests is a present-day snapshot; asking it about 2011 would be an
// anachronism. Asking it about business handled by the sitting parliament is
// simply asking who is in the room now.
import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { classifyBillCached, hypergeomTail } from './lib/metrics.mjs';

const OUT = 'public/data';
const read = (f) => JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8'));
const det = (...p) => { const h = createHash('sha1').update(p.join('|')).digest('hex'); return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`; };

const pre = read('preconsultations.json');
const register = read('person_interest.json');
const stints = read('person_committee_history.json');
const overrides = JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8')).sectors;

// --- 0. hygiene ------------------------------------------------------------
// The source carries a small number of impossible dates (one sitting stamped
// 4201). Sittings are bounded to the range the register plausibly covers and
// the discards are reported, never silently dropped.
const TODAY = new Date().toISOString().slice(0, 10);
const clean = pre.filter((r) => r.date >= '1990-01-01' && r.date <= TODAY);
const discarded = pre.length - clean.length;
const withCommittee = clean.filter((r) => r.committee);

// --- 1. census -------------------------------------------------------------
const byYear = {};
for (const r of clean) {
  const y = r.date.slice(0, 4);
  (byYear[y] ??= { year: y, days: new Set(), rows: 0, businesses: new Set() });
  byYear[y].rows++;
  byYear[y].days.add(`${r.committee || '?'}|${r.date}`);
  byYear[y].businesses.add(r.business);
}
const yearSeries = Object.values(byYear)
  .map((y) => ({ year: y.year, sittings: y.days.size, bill_rows: y.rows, businesses: y.businesses.size }))
  .sort((a, b) => a.year.localeCompare(b.year));

const committeeLoad = {};
for (const r of withCommittee) {
  (committeeLoad[r.committee] ??= { committee: r.committee, days: new Set(), businesses: new Set() });
  committeeLoad[r.committee].days.add(r.date);
  committeeLoad[r.committee].businesses.add(r.business);
}
const load = Object.values(committeeLoad)
  .map((c) => ({ committee: c.committee, sittings: c.days.size, businesses: c.businesses.size }))
  .sort((a, b) => b.sittings - a.sittings);

// --- 2. the hardest-worked dossiers ---------------------------------------
// A row is one committee sitting on one BILL, and a package can carry dozens of
// bills — the treaty package 17.040 covers 41 partner states, so a single
// afternoon in committee produces 86 rows. Counting rows would have ranked
// clerical volume as legislative contest. Sittings are therefore counted as
// distinct committee-days.
const perBusiness = new Map();
for (const r of clean) {
  if (!perBusiness.has(r.business)) perBusiness.set(r.business, { business: r.business, short: r.business_short, title: r.title, type: r.business_type, days: new Set(), rows: 0, committees: new Set(), first: r.date, last: r.date });
  const b = perBusiness.get(r.business);
  b.rows++;
  b.days.add(`${r.committee || '?'}|${r.date}`);
  if (r.committee) {
    b.committees.add(r.committee);
    (b.perCommittee ??= new Map()).set(r.committee, (b.perCommittee.get(r.committee) || new Set()).add(r.date));
  }
  if (r.date < b.first) b.first = r.date;
  if (r.date > b.last) b.last = r.date;
}
const worked = [...perBusiness.values()]
  .map((b) => ({
    business: b.short, title: b.title, type: b.type, sittings: b.days.size, rows: b.rows,
    // The measure of contest. A routine annual report is reviewed once by each
    // of twenty-two committees and would otherwise top a ranking by total
    // committee-days; a genuinely fought text is one that goes back to the SAME
    // committee again and again.
    most_days_in_one_committee: Math.max(0, ...[...(b.perCommittee?.values() || [])].map((d) => d.size)),
    busiest_committee: [...(b.perCommittee?.entries() || [])].sort((x, y) => y[1].size - x[1].size)[0]?.[0] || null,
    committees: b.committees.size, first: b.first, last: b.last,
    days_in_committee: Math.round((new Date(b.last) - new Date(b.first)) / 86400000),
    url: `https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=${b.business}`,
  }))
  // Repetition turned out not to measure contest: the source records scheduled
  // preconsultation events, and no business appears in the same committee more
  // than twice. What it does record honestly is ELAPSED time — how long a text
  // sat in the committee stage between its first and last recorded sitting —
  // and how many separate committees it had to pass. Rank on that instead.
  .sort((a, b) => b.days_in_committee - a.days_in_committee || b.committees - a.committees);
// How long business sits in the committee stage, in years.
const elapsedBands = { '<1y': 0, '1-2y': 0, '2-4y': 0, '4-8y': 0, '8y+': 0 };
for (const b of worked) {
  const y = b.days_in_committee / 365.25;
  elapsedBands[y < 1 ? '<1y' : y < 2 ? '1-2y' : y < 4 ? '2-4y' : y < 8 ? '4-8y' : '8y+']++;
}
// Most business has exactly one recorded preconsultation, so the median over
// everything is zero and says nothing. The informative figures are the share
// that never comes back, and the elapsed time for those that do.
// "Two sittings" is not the same as "came back": two committees can take the
// same text on the same day, which is one pass through the stage, not two. The
// split that matters is whether any time elapsed at all.
const med = (a) => { const x = [...a].sort((p, q) => p - q); return x.length ? x[x.length >> 1] : null; };
const returned = worked.filter((b) => b.days_in_committee > 0);
const medianElapsed = med(returned.map((b) => b.days_in_committee));
const singleSitting = worked.length - returned.length;

// --- 3. exposure: business routed into an enriched room --------------------
const TERM52_START = '2023-12-04';
const tiedBySector = new Map();
for (const r of register) {
  if (!r.paid) continue;
  const sector = classifyBillCached(r.interest, overrides);
  if (!sector) continue;
  if (!tiedBySector.has(sector)) tiedBySector.set(sector, new Set());
  tiedBySector.get(sector).add(r.person_number);
}

// Committee names are written differently in the two registers: the sitting
// record says "Kommission für Wirtschaft und Abgaben Nationalrat", the
// membership record says "... NR". Joining them raw silently matched a handful
// of legacy rows and produced committees of seven members, which is not a thing
// that exists — real National Council committees seat about twenty-five. The
// normaliser below is the join, and the match rate is reported in the output so
// a future divergence in naming shows up as a number instead of as a quiet
// undercount.
const norm = (x) => (x || '').toLowerCase()
  .replace(/[äàâ]/g, 'a').replace(/[öô]/g, 'o').replace(/[üû]/g, 'u').replace(/[éèê]/g, 'e')
  .replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim()
  .replace(/\bdes nationalrates\b/, 'nationalrat').replace(/\bdes standerates\b/, 'standerat')
  .replace(/\bnr\b/, 'nationalrat').replace(/\bsr\b/, 'standerat');

// The baseline must be the pool the committee is actually drawn from. A
// National Council committee cannot seat a Ständerat member, so testing it
// against all 246 parliamentarians would use a null model that can produce
// draws the real process never makes.
const currentStints = stints.filter((s) => s.from && s.from <= TODAY && (!s.to || s.to >= TODAY));
const chamberPool = { Nationalrat: new Set(), 'Ständerat': new Set() };
for (const s of currentStints) if (chamberPool[s.council]) chamberPool[s.council].add(s.person_number);

const seats = new Map();           // normalised committee -> {council, members:Set}
for (const s of currentStints) {
  const k = norm(s.committee);
  if (!seats.has(k)) seats.set(k, { council: s.council, members: new Set() });
  seats.get(k).members.add(s.person_number);
}

const roomCache = new Map();       // `${committee}|${sector}` -> enrichment
let joinHit = 0, joinMiss = 0;
const missedCommittees = new Set();
function room(committeeRaw, sector) {
  const key = `${norm(committeeRaw)}|${sector}`;
  if (roomCache.has(key)) return roomCache.get(key);
  const seat = seats.get(norm(committeeRaw));
  if (!seat) { joinMiss++; missedCommittees.add(committeeRaw); roomCache.set(key, null); return null; }
  joinHit++;
  const pool = chamberPool[seat.council];
  let out = null;
  const members = pool ? [...seat.members].filter((p) => pool.has(p)) : [];
  const tied = tiedBySector.get(sector);
  if (pool && members.length >= 7 && tied && tied.size) {
    const N = pool.size;
    const K = [...tied].filter((p) => pool.has(p)).length;
    const k = members.filter((p) => tied.has(p)).length;
    if (K > 0) {
      const pv = hypergeomTail(k, N, K, members.length);
      out = {
        committee: committeeRaw, council: seat.council, sector,
        committee_size: members.length, tied_on_committee: k,
        chamber: N, tied_in_chamber: K,
        ratio: +((k / members.length) / (K / N)).toFixed(2),
        p: Math.round(pv * 1e4) / 1e4,
      };
    }
  }
  roomCache.set(key, out);
  return out;
}

const current = withCommittee.filter((r) => r.date >= TERM52_START);
const seen = new Set();
const exposure = { classified: 0, unclassified: 0, enriched: 0, tested: 0, by_sector: {} };
const ratios = [];
const exposedBusinesses = [];
for (const r of current) {
  const key = `${r.business}|${r.committee}`;
  if (seen.has(key)) continue;              // count each business-committee pair once
  seen.add(key);
  const sector = classifyBillCached(r.title, overrides);
  if (!sector) { exposure.unclassified++; continue; }
  exposure.classified++;
  const e = room(r.committee, sector);
  if (!e) continue;
  exposure.tested++;
  const s = (exposure.by_sector[sector] ??= { sector, tested: 0, enriched: 0, ratios: [], tied_in_chamber: {} });
  s.tested++;
  s.tied_in_chamber[e.council] = e.tied_in_chamber;   // the baseline differs per chamber
  // A density ratio built on a chamber baseline of one or two declared ties is
  // arithmetic, not measurement: one member moving committee swings it by a
  // factor of two. Sectors that thin are counted and excluded from the ratio.
  if (e.tied_in_chamber >= 5) { ratios.push(e.ratio); s.ratios.push(e.ratio); }
  // "enriched" = more tied members than a random committee of that size would
  // hold, at p<0.05. This is a screen over rooms, not a claim about the bill.
  if (e.p < 0.05 && e.tied_on_committee >= 2) {
    exposure.enriched++; s.enriched++;
    exposedBusinesses.push({ business: r.business_short, title: r.title, committee: r.committee, sector, ...{ ratio: e.ratio, p: e.p, tied_on_committee: e.tied_on_committee, committee_size: e.committee_size } });
  }
}
// The headline that needs no significance test at all. For every business, the
// density of sector-tied members in the room it was sent to, divided by the
// density in its chamber. A value of 1 means business is routed to committees
// with an ordinary share of tied members; above 1 means the rooms handling a
// subject are denser in ties to that subject than the chamber is.
const median = (a) => { if (!a.length) return null; const b = [...a].sort((x, y) => x - y); const m = b.length >> 1; return +(b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2).toFixed(2); };
const mean = (a) => (a.length ? +(a.reduce((x, y) => x + y, 0) / a.length).toFixed(2) : null);
for (const s of Object.values(exposure.by_sector)) {
  s.share = s.tested ? +(s.enriched / s.tested).toFixed(3) : null;
  s.median_density_ratio = s.ratios.length ? median(s.ratios) : null;
  s.density_ratio_basis = s.ratios.length;
  s.declared_ties_in_chamber = s.tied_in_chamber;    // { Nationalrat: n of 200, Ständerat: n of 46 }
  delete s.ratios; delete s.tied_in_chamber;
}
const bySector = Object.values(exposure.by_sector).sort((a, b) => b.tested - a.tested);
const rooms = [...roomCache.values()].filter(Boolean).sort((a, b) => a.p - b.p);
const nRoomTests = rooms.length;
const bonferroni = nRoomTests ? +(0.05 / nRoomTests).toFixed(5) : null;

const doc = {
  schema: 'evidence-layer/committee-pipeline@1',
  generated_at: new Date().toISOString(),
  question: 'The chamber ratifies; the committee decides. What does the committee stage carry, and whose room does business pass through?',
  coverage: {
    bill_rows: clean.length,
    sittings: new Set(clean.map((r) => `${r.committee || '?'}|${r.date}`)).size,
    rows_discarded_as_impossible_dates: discarded,
    rows_without_a_named_committee: clean.length - withCommittee.length,
    businesses: perBusiness.size,
    committees: load.length,
    range: [yearSeries[0]?.year, yearSeries.at(-1)?.year],
  },
  committee_name_join: { matched_lookups: joinHit, unmatched_lookups: joinMiss, unmatched_committees: [...missedCommittees] },
  method: 'Preconsultation sittings from the parliamentary OData service, one row per committee sitting on a business. Exposure: for each business-committee pair since the start of term 52, the business title is classified into a sector and the committee is tested for over-representation of members holding a PAID declared tie in that sector (exact hypergeometric against everyone currently holding a committee seat). Descriptive, not causal.',
  findings: {
    census: { by_year: yearSeries, by_committee: load.slice(0, 25) },
    longest_running_dossiers: worked.filter((b) => b.committees >= 2).slice(0, 30),
    time_in_the_committee_stage: {
      businesses: worked.length,
      handled_within_a_single_day: singleSitting,
      share_within_a_single_day: worked.length ? +(singleSitting / worked.length).toFixed(3) : null,
      returning_to_committee_later: returned.length,
      median_days_when_it_returns: medianElapsed,
      over_eight_years: elapsedBands['8y+'],
      bands: elapsedBands,
      note: 'Elapsed days between the first and last recorded preconsultation sitting. Most business is recorded once and shows zero, so the median is computed only over business whose first and last sitting fall on different days.',
    },
    exposure: {
      window_from: TERM52_START,
      business_committee_pairs: exposure.classified + exposure.unclassified,
      classified_into_a_sector: exposure.classified,
      testable: exposure.tested,
      density_ratio_basis: ratios.length,
      density_ratio_excluded_thin_sectors: exposure.tested - ratios.length,
      median_density_ratio: median(ratios),
      mean_density_ratio: mean(ratios),
      share_routed_to_a_denser_than_chamber_room: ratios.length ? +(ratios.filter((r) => r > 1).length / ratios.length).toFixed(3) : null,
      passed_through_an_enriched_committee_uncorrected: exposure.enriched,
      share_uncorrected: exposure.tested ? +(exposure.enriched / exposure.tested).toFixed(3) : null,
      STATUS: 'The per-room enrichment screen runs at an uncorrected alpha of 0.05. Across all committee-sector pairs tested it is NOT significant after Bonferroni correction, so the share figure is a LEAD, not a publishable positive. The density ratio above it is descriptive and needs no test.',
      by_sector: bySector,
    },
    rooms_tested: rooms,
    multiple_testing: { n_room_tests: nRoomTests, bonferroni_alpha: bonferroni, rooms_surviving_correction: rooms.filter((r) => r.p < bonferroni).length },
  },
  caveats: [
    'The density ratio is computed only where at least five members of the chamber declare a paid tie in the sector. Below that the ratio is dominated by single individuals; the excluded count is published.',
    'The density ratio is descriptive: it says how dense the receiving room is in relevant ties compared with its chamber, and nothing about whether that density changed any text. A ratio above 1 is the expected consequence of a militia parliament assigning members to committees matching their professional background.',
    'The record counts scheduled preconsultation events, not every hour a committee spent on a text: no business appears before the same committee more than twice, so repetition cannot be used as a measure of how contested something was. Elapsed time and the number of committees traversed are what the source supports.',
    'The source publishes one row per committee, per BILL, per day. A package carrying many bills therefore produces many rows for a single afternoon, so sittings are counted as distinct committee-days and the raw row count is published beside them.',
    'A committee sitting on a business is not evidence that anything was changed, let alone changed by an outside interest. This measures WHERE business is handled, not what happened to it.',
    'Sector labels come from a keyword classifier over the business title. Titles are short and often procedural, so a large share cannot be classified at all and the classified ones carry ordinary keyword-matching error.',
    'Enrichment is computed once per committee-sector pair and then attributed to every business routed there, so the business counts are NOT independent tests — they measure how much traffic flows through a given room, nothing more.',
    'Committee composition and declared ties are both present-day. The exposure figure is therefore restricted to business handled since the start of the current term; the census and the dossier ranking are not restricted and carry no tie claim.',
    'Interest ties are self-declared. A member with no declared tie may still have one; the register records what was filed.',
    'Holding a paid mandate in a sector and sitting on that sector\'s committee is normal and expected in a militia parliament — it is the design, not a deviation from it. Over-representation is a description of composition, not an allegation about any member.',
    'Committee composition is joined from the membership register by normalised name; the number of lookups that failed to join is published in committee_name_join. Sub-committees and ad-hoc bodies do not appear in the membership register and are therefore never tested.',
    'The Preconsultation record thins sharply before the mid-1990s; year-on-year growth in the early series is publication coverage, not activity.',
  ],
  sources: {
    preconsultations: 'https://ws.parlament.ch/odata.svc/Preconsultation',
    committees: 'https://ws.parlament.ch/odata.svc/MemberCommitteeHistory',
    ties: 'https://ws.parlament.ch/odata.svc/PersonInterest',
  },
  exposed_examples: exposedBusinesses.slice(0, 40),
};
writeFileSync(`${OUT}/committee_pipeline.json`, JSON.stringify(doc, null, 1));
console.log(`committee pipeline: ${doc.coverage.sittings} sittings (${clean.length} bill rows) · ${perBusiness.size} businesses · ${load.length} committees (${discarded} impossible dates dropped)`);
console.log(`exposure since ${TERM52_START}: ${exposure.tested} testable business-committee pairs, ${exposure.enriched} through an enriched room (${(100 * exposure.enriched / (exposure.tested || 1)).toFixed(1)}%)`);
console.log(`rooms: ${nRoomTests} committee-sector tests, ${rooms.filter((r) => r.p < bonferroni).length} survive Bonferroni (alpha=${bonferroni})`);
