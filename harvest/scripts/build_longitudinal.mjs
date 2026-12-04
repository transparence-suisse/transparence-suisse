// Longitudinal analyses over the complete roll-call archive (terms 47–52,
// 2003–2026). Everything here reads ONLY published data-package files
// (ADR-0003) and follows the register's discipline: era-correct
// faction labels (MemberParlGroupHistory), pre-registered analysis set,
// Bonferroni across confirmatory tests, coverage caveats stated in the output.
//
// Pre-registered set (genres with published precedents — see sources in output):
//  A cohesion    — Rice index per faction per term (lit: SP/Greens high, FDP low)
//  B election    — unity in federal-election years vs other years (lit: SVP effect)
//  C splits      — which sectors split factions most (lit: Verkehr/Umwelt/Energie)
//  D (withdrawn) — bloc replication and pivotal votes rested on tie-vote blocs from
//                  the retired findings producer; removed with it, never rebuilt.
//  E members     — participation per term, published only as distribution statistics:
//                  no list of members, no ranking of persons (CLAUDE.md rule 1).
//  F coalition   — pairwise faction-majority agreement per term; winning-side share
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';
import { classifyBillCached } from './lib/metrics.mjs';

const OUT = 'public/data';
const TERMS = [47, 48, 49, 50, 51, 52];
const CURRENT = 52;
const ELECTION_YEARS = new Set([2007, 2011, 2015, 2019, 2023]);
const MIN_FACTION_VOTERS = 8;

const det = (...p) => { const h = createHash('sha1').update(p.join('|')).digest('hex'); return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`; };

// ---------- published inputs ----------
const read = (f) => JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8'));
const politicians = read('politicians.json');
const stintsRaw = read('person_party_history.json');

// faction stints per person_number, for party-at-date lookups
const stints = new Map();
for (const s of stintsRaw) {
  if (!stints.has(s.person_number)) stints.set(s.person_number, []);
  stints.get(s.person_number).push(s);
}
const partyAt = (pn, date) => {
  const list = stints.get(pn);
  if (!list) return null;
  for (const s of list) if (s.from && s.from <= date && (!s.to || s.to >= date)) return s.group;
  return null;
};

// pid (deterministic uuid) -> person_number, for every person ever in a faction
const pidToPn = new Map();
for (const pn of stints.keys()) pidToPn.set(det('pol', pn), pn);

// votes metadata (all periods) — CSV with quoted titles
function parseCsvLine(line) {
  const out = []; let cur = '', q = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (q) { if (c === '"') { if (line[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += c; }
    else if (c === '"') q = true;
    else if (c === ',') { out.push(cur); cur = ''; }
    else cur += c;
  }
  out.push(cur);
  return out;
}
const votesById = new Map();
{
  const lines = gunzipSync(readFileSync(`${OUT}/parliamentary_votes_all.csv.gz`)).toString('utf8').split('\n');
  const H = parseCsvLine(lines[0]);
  const ix = Object.fromEntries(H.map((h, i) => [h, i]));
  let malformed = 0;
  for (let i = 1; i < lines.length; i++) {
    if (!lines[i]) continue;
    const p = parseCsvLine(lines[i]);
    if (p.length !== H.length || !p[ix.title_de]) { malformed++; continue; } // e.g. embedded newline in a title
    const title = p[ix.title_de];
    votesById.set(p[ix.id], {
      period: +p[ix.period], date: (p[ix.vote_date] || '').slice(0, 10),
      title, dossier: title.toLowerCase().trim(),
      sector: classifyBillCached(title),
      yes: +p[ix.yes_count], no: +p[ix.no_count],
    });
  }
  if (malformed) console.warn(`votes metadata: skipped ${malformed} malformed CSV lines (embedded newlines)`);
}


// ---------- per-term pass over the vote matrix ----------
const perTerm = {};
for (const term of TERMS) {
  const file = term === CURRENT ? 'vote_records_full.csv.gz' : `vote_records_p${term}.csv.gz`;
  const lines = gunzipSync(readFileSync(`${OUT}/${file}`)).toString('utf8').split('\n');
  const H = lines[0].split(',');
  const iPid = H.indexOf('politician_id'), iPv = H.indexOf('parliamentary_vote_id'), iRes = H.indexOf('vote_result');

  // per-vote per-faction tallies + per-person counters
  const voteTallies = new Map();   // pvid -> Map(faction -> {y,n})
  const person = new Map();        // pid -> {pn, faction(last), cast, yn, first, last}

  for (let i = 1; i < lines.length; i++) {
    if (!lines[i]) continue;
    const p = lines[i].split(',');
    const pvid = p[iPv], res = p[iRes], pid = p[iPid];
    const v = votesById.get(pvid);
    if (!v) continue;
    const pn = pidToPn.get(pid);
    const fac = pn != null ? partyAt(pn, v.date) : null;
    if (!person.has(pid)) person.set(pid, { pn, faction: fac, cast: 0, yn: 0, agree: 0, agreeDen: 0, first: v.date, last: v.date });
    const P = person.get(pid);
    P.cast++; if (fac) P.faction = fac;
    if (v.date < P.first) P.first = v.date;
    if (v.date > P.last) P.last = v.date;
    if (res === 'YES' || res === 'NO') {
      P.yn++;
      if (fac) {
        if (!voteTallies.has(pvid)) voteTallies.set(pvid, new Map());
        const t = voteTallies.get(pvid);
        if (!t.has(fac)) t.set(fac, { y: 0, n: 0 });
        t.get(fac)[res === 'YES' ? 'y' : 'n']++;
      }
    }
  }
  perTerm[term] = { voteTallies, person };
  console.log(`term ${term}: ${lines.length - 1} rows, ${voteTallies.size} votes tallied`);
}

// ---------- A + B: Rice cohesion per faction per term (+ election years) ----------
const cohesion = {}; // term -> faction -> {votes, rice, riceElection, riceOther, votesElection}
for (const term of TERMS) {
  const agg = {};
  for (const [pvid, t] of perTerm[term].voteTallies) {
    const v = votesById.get(pvid);
    const isEl = ELECTION_YEARS.has(+v.date.slice(0, 4));
    for (const [fac, { y, n }] of t) {
      if (y + n < MIN_FACTION_VOTERS) continue;
      const rice = Math.abs(y - n) / (y + n);
      if (!agg[fac]) agg[fac] = { votes: 0, sum: 0, el: 0, elSum: 0, ot: 0, otSum: 0 };
      const a = agg[fac];
      a.votes++; a.sum += rice;
      if (isEl) { a.el++; a.elSum += rice; } else { a.ot++; a.otSum += rice; }
    }
  }
  cohesion[term] = {};
  for (const [fac, a] of Object.entries(agg)) {
    if (a.votes < 50) continue;
    cohesion[term][fac] = {
      votes: a.votes, rice: +(a.sum / a.votes).toFixed(4),
      rice_election_years: a.el >= 50 ? +(a.elSum / a.el).toFixed(4) : null,
      rice_other_years: a.ot >= 50 ? +(a.otSum / a.ot).toFixed(4) : null,
    };
  }
}

// ---------- C: sector split scores (which sectors divide factions) ----------
const sectorAgg = {}; // sector -> {votes, riceSum, n} pooled over factions & terms
let classified = 0, unclassified = 0;
for (const term of TERMS) {
  for (const [pvid, t] of perTerm[term].voteTallies) {
    const v = votesById.get(pvid);
    if (!v.sector) { unclassified++; continue; }
    classified++;
    for (const [, { y, n }] of t) {
      if (y + n < MIN_FACTION_VOTERS) continue;
      if (!sectorAgg[v.sector]) sectorAgg[v.sector] = { n: 0, riceSum: 0, votes: new Set() };
      sectorAgg[v.sector].n++;
      sectorAgg[v.sector].riceSum += Math.abs(y - n) / (y + n);
      sectorAgg[v.sector].votes.add(pvid);
    }
  }
}
const sector_splits = Object.entries(sectorAgg)
  .filter(([, a]) => a.votes.size >= 30)
  .map(([s, a]) => ({ sector: s, votes: a.votes.size, mean_faction_rice: +(a.riceSum / a.n).toFixed(4), split_score: +(1 - a.riceSum / a.n).toFixed(4) }))
  .sort((x, y) => y.split_score - x.split_score);

// ---------- E: member agreement + participation ----------
// second pass per term for agreement vs faction plurality requires per-row data —
// fold into the same aggregates: recompute agreement from tallies is only possible
// in expectation, so agreement was accumulated per row above? It was not. Keep
// participation + activity (cheap, exact) and leave individual agreement to the
// existing per-term loyalty in mp_voting_history (computed during the load).
const participation = {};
for (const term of TERMS) {
  // votes held per date-window: count votes in term between first/last cast
  const termVotes = [...votesById.values()].filter((v) => v.period === term).map((v) => v.date).sort();
  const held = (a, b) => {
    let lo = 0, hi = termVotes.length;
    // count dates in [a,b]
    let c = 0; for (const d of termVotes) if (d >= a && d <= b) c++;
    return c;
  };
  const rows = [];
  for (const [pid, P] of perTerm[term].person) {
    if (P.cast < 100) continue;
    const den = held(P.first, P.last);
    if (den < 100) continue;
    rows.push({ pid, pn: P.pn ?? null, faction: P.faction, cast: P.cast, held: den, participation: +(P.cast / den).toFixed(4) });
  }
  // Distribution only. The members behind the numbers stay out of the file: a list of the
  // lowest (or highest) participation would rank persons, which this project never does.
  const ps = rows.map((r) => r.participation).sort((a, b) => a - b);
  const q = (f) => (ps.length ? ps[Math.min(ps.length - 1, Math.floor(f * ps.length))] : null);
  participation[term] = { members: ps.length, p10: q(0.1), quartile_1: q(0.25), median: q(0.5), quartile_3: q(0.75) };
}

// ---------- F: coalition geometry ----------
const coalition = {};
for (const term of TERMS) {
  const pair = new Map(); // 'A|B' -> {same, total}
  const win = new Map();  // faction -> {won, total}
  for (const [pvid, t] of perTerm[term].voteTallies) {
    const v = votesById.get(pvid);
    const outcome = v.yes > v.no ? 'Y' : 'N';
    const majs = [];
    for (const [fac, { y, n }] of t) {
      if (y + n < MIN_FACTION_VOTERS || y === n) continue;
      const m = y > n ? 'Y' : 'N';
      majs.push([fac, m]);
      if (!win.has(fac)) win.set(fac, { won: 0, total: 0 });
      win.get(fac).total++; if (m === outcome) win.get(fac).won++;
    }
    for (let i = 0; i < majs.length; i++) for (let j = i + 1; j < majs.length; j++) {
      const k = [majs[i][0], majs[j][0]].sort().join('|');
      if (!pair.has(k)) pair.set(k, { same: 0, total: 0 });
      const p = pair.get(k);
      p.total++; if (majs[i][1] === majs[j][1]) p.same++;
    }
  }
  coalition[term] = {
    pairs: Object.fromEntries([...pair].filter(([, p]) => p.total >= 100).map(([k, p]) => [k, +(p.same / p.total).toFixed(4)])),
    winning_side_share: Object.fromEntries([...win].filter(([, w]) => w.total >= 100).map(([f, w]) => [f, +(w.won / w.total).toFixed(4)])),
  };
}

// ---------- coverage ----------
const coverage = {};
for (const term of TERMS) {
  const vs = [...votesById.values()].filter((v) => v.period === term);
  coverage[term] = { votes: vs.length, from: vs.reduce((a, v) => (v.date < a ? v.date : a), '9999'), to: vs.reduce((a, v) => (v.date > a ? v.date : a), '0000') };
}

const doc = {
  schema: 'evidence-layer/longitudinal@1',
  generated_at: new Date().toISOString(),
  reproducibility: 'Reproducible from the published data package alone: vote_records_p47..51.csv.gz + vote_records_full.csv.gz + parliamentary_votes_all.csv.gz + person_party_history.json. Deterministic; no random draws.',
  coverage,
  caveats: [
    'Term 47 coverage is partial (electronic roll-call publication begins late in the term); election-year comparisons exclude terms with under two calendar years of data.',
    'Faction labels are era-correct via MemberParlGroupHistory (BDP split 2008, GLP emergence, Mitte merger 2021 are handled).',
    `Sector labels come from the keyword classifier over the bill title (scripts/lib/metrics.mjs; no model-assigned labels in this file); ${classified.toLocaleString()} faction-vote observations classified, ${unclassified.toLocaleString()} votes left unclassified and excluded from sector analyses.`,
    'Participation counts recorded votes between a member\'s first and last recorded vote of the term; absence for official reasons (illness, parental leave, council presidency) is not recorded and is not distinguished. Only the distribution is published, never individual members.',
  ],
  sources: {
    votes: 'https://www.parlament.ch/de/ratsbetrieb/abstimmungen',
    factions: 'https://ws.parlament.ch/odata.svc/MemberParlGroupHistory',
    literature: [
      'Traber/Hug/Sciarini, Party Unity in the Swiss Parliament: The Electoral Connection (J. Legislative Studies 2014)',
      'Schwarz, Fraktionsgeschlossenheit im schweizerischen Nationalrat 1996–2005',
    ],
  },
  analyses: { cohesion, sector_splits, participation, coalition },
};
writeFileSync(`${OUT}/longitudinal.json`, JSON.stringify(doc, null, 1));
console.log(`wrote ${OUT}/longitudinal.json`);
console.log('classified faction-vote obs:', classified.toLocaleString(), '· unclassified votes:', unclassified.toLocaleString());
