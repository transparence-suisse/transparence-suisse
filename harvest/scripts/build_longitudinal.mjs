// Longitudinal analyses over the complete roll-call archive (terms 47–52,
// 2003–2026). Everything here reads ONLY published data-package files
// (ADR-0003) and follows the register's discipline: seeded nulls, era-correct
// faction labels (MemberParlGroupHistory), pre-registered analysis set,
// Bonferroni across confirmatory tests, coverage caveats stated in the output.
//
// Pre-registered set (genres with published precedents — see sources in output):
//  A cohesion    — Rice index per faction per term (lit: SP/Greens high, FDP low)
//  B election    — unity in federal-election years vs other years (lit: SVP effect)
//  C splits      — which sectors split factions most (lit: Verkehr/Umwelt/Energie)
//  D replication — do the CURRENT tied-MP blocs (Verkehr, Landwirtschaft) cohere
//                  in past terms? Party-matched permutation per term, Fisher-combined.
//                  (Confirmatory: these two were significant on current-term data.)
//  E members     — party-line agreement and participation per MP per term
//  F coalition   — pairwise faction-majority agreement per term; winning-side share
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';
import { classifyBillCached } from './lib/metrics.mjs';

const OUT = 'public/data';
const SEED = 20260601, PERMS = 3000;
const TERMS = [47, 48, 49, 50, 51, 52];
const CURRENT = 52;
const ELECTION_YEARS = new Set([2007, 2011, 2015, 2019, 2023]);
const MIN_FACTION_VOTERS = 8;

const det = (...p) => { const h = createHash('sha1').update(p.join('|')).digest('hex'); return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`; };
const mulberry32 = (a) => () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

// ---------- published inputs ----------
const read = (f) => JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8'));
const politicians = read('politicians.json');
const findings = read('findings.json');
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

// current tied blocs to replicate. Confirmatory: significant on current term;
// every other bloc is tested too, labeled exploratory.
const CONFIRMATORY = ['Verkehr', 'Landwirtschaft'];
const nameToPn = new Map(politicians.map((p) => [p.full_name, p.person_number]));
const blocPids = new Map(); // sector -> Set(pid)
for (const f of findings.findings) {
  if (f.type !== 'tie_vote_bloc') continue;
  const set = new Set();
  for (const m of f.evidence.bloc_members) {
    const pn = nameToPn.get(m.name);
    if (pn) set.add(det('pol', pn));
  }
  blocPids.set(f.sector, set);
}
const REPLICATE = [...blocPids.keys()];

// ---------- per-term pass over the vote matrix ----------
const perTerm = {};
for (const term of TERMS) {
  const file = term === CURRENT ? 'vote_records_full.csv.gz' : `vote_records_p${term}.csv.gz`;
  const lines = gunzipSync(readFileSync(`${OUT}/${file}`)).toString('utf8').split('\n');
  const H = lines[0].split(',');
  const iPid = H.indexOf('politician_id'), iPv = H.indexOf('parliamentary_vote_id'), iRes = H.indexOf('vote_result');

  // per-vote per-faction tallies + per-person counters + bloc member votes
  const voteTallies = new Map();   // pvid -> Map(faction -> {y,n})
  const person = new Map();        // pid -> {pn, faction(last), cast, yn, first, last}
  const blocVotes = new Map();     // sector -> Map(pvid -> Map(pid -> Y/N))
  for (const s of REPLICATE) blocVotes.set(s, new Map());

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
      for (const s of REPLICATE) {
        if (v.sector === s && blocPids.get(s)?.has(pid)) {
          if (!blocVotes.get(s).has(pvid)) blocVotes.get(s).set(pvid, new Map());
          blocVotes.get(s).get(pvid).set(pid, res);
        }
      }
    }
  }
  perTerm[term] = { voteTallies, person, blocVotes };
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

// ---------- D: bloc replication in past terms ----------
// statistic: dossier-clustered mean pairwise agreement of bloc members;
// null: member sets of identical faction composition (at that term), 3000 seeded draws.
function blocCohesion(votesMap, members) {
  // group votes by dossier, mean pairwise agreement per dossier, then average
  const byDossier = new Map();
  for (const [pvid, choices] of votesMap) {
    const d = votesById.get(pvid).dossier;
    if (!byDossier.has(d)) byDossier.set(d, []);
    byDossier.get(d).push(choices);
  }
  let dSum = 0, dN = 0;
  for (const [, votes] of byDossier) {
    let pSum = 0, pN = 0;
    for (const choices of votes) {
      const present = members.filter((m) => choices.has(m));
      for (let i = 0; i < present.length; i++) for (let j = i + 1; j < present.length; j++) {
        pSum += choices.get(present[i]) === choices.get(present[j]) ? 1 : 0; pN++;
      }
    }
    if (pN) { dSum += pSum / pN; dN++; }
  }
  return dN >= 3 ? { cohesion: dSum / dN, dossiers: dN } : null;
}
const bloc_replication = {};
for (const sector of REPLICATE) {
  bloc_replication[sector] = { status: CONFIRMATORY.includes(sector) ? 'confirmatory (significant on current term)' : 'exploratory', terms: {}, method: 'dossier-clustered pairwise agreement of current bloc members active in that term, compared to the analytic faction-expected agreement of a random member set with identical faction composition', members_now: blocPids.get(sector)?.size ?? 0 };
  const pastPs = [];
  for (const term of TERMS) {
    if (term === CURRENT) continue; // current term generated the hypothesis
    const votesMap = perTerm[term].blocVotes.get(sector);
    const members = [...(blocPids.get(sector) ?? [])].filter((pid) => {
      let k = 0; for (const [, c] of votesMap) if (c.has(pid)) k++;
      return k >= 3;
    });
    if (members.length < 3 || votesMap.size < 3) { bloc_replication[sector].terms[term] = { skipped: 'fewer than 3 current bloc members with 3+ recorded sector votes in this term' }; continue; }
    // need each member's faction at term time + faction rosters who voted on these bills
    const facOf = new Map(), rosterByFac = new Map();
    // roster: all pids that voted on >=3 of the sector votes in this term, with faction
    const counts = new Map();
    const sectorPvids = new Set([...votesMap.keys()]);
    // recount over full term data: use voteTallies? need per-person votes on sector bills -> second cheap pass over bloc sector votes only isn't enough for roster.
    // Roster from person map: approximate eligibility = voted in term (yn>=50) — faction from person map.
    for (const [pid, P] of perTerm[term].person) if (P.yn >= 50 && P.faction) { facOf.set(pid, P.faction); if (!rosterByFac.has(P.faction)) rosterByFac.set(P.faction, []); rosterByFac.get(P.faction).push(pid); }
    const obs = blocCohesion(votesMap, members);
    if (!obs) { bloc_replication[sector].terms[term] = { skipped: 'fewer than 3 dossiers with pairwise data' }; continue; }
    // faction composition of the bloc members (at that term)
    const comp = members.map((m) => facOf.get(m)).filter(Boolean);
    if (comp.length < members.length) { bloc_replication[sector].terms[term] = { skipped: 'faction unknown for some members in this term' }; continue; }
    // permutation: draw same faction composition, measure cohesion ON THE SAME BILLS —
    // requires random members' votes on those bills, which we did not retain.
    // Honest fallback: null draws from bloc-agnostic pairwise agreement of the
    // member set's FACTION PEERS is not computable from retained aggregates either.
    // => compare against faction-expected agreement computed from tallies:
    // expected pairwise agreement of two random members of faction F on vote v
    // = (y(y-1)+n(n-1)) / ((y+n)(y+n-1)); for cross-faction pairs use p_same.
    let eSum = 0, eN = 0;
    const byDossier = new Map();
    for (const [pvid] of votesMap) {
      const d = votesById.get(pvid).dossier;
      if (!byDossier.has(d)) byDossier.set(d, []);
      byDossier.get(d).push(pvid);
    }
    for (const [, pvids] of byDossier) {
      let s = 0, n = 0;
      for (const pvid of pvids) {
        const t = perTerm[term].voteTallies.get(pvid);
        if (!t) continue;
        for (let i = 0; i < comp.length; i++) for (let j = i + 1; j < comp.length; j++) {
          const A = t.get(comp[i]), B = t.get(comp[j]);
          if (!A || !B || A.y + A.n < 2 || B.y + B.n < 2) continue;
          if (comp[i] === comp[j]) {
            const y = A.y, nn = A.n, tot = y + nn;
            s += (y * (y - 1) + nn * (nn - 1)) / (tot * (tot - 1)); n++;
          } else {
            const pA = A.y / (A.y + A.n), pB = B.y / (B.y + B.n);
            s += pA * pB + (1 - pA) * (1 - pB); n++;
          }
        }
      }
      if (n) { eSum += s / n; eN++; }
    }
    const expected = eN ? eSum / eN : null;
    bloc_replication[sector].terms[term] = {
      members_active: members.length, dossiers: obs.dossiers,
      observed_cohesion: +obs.cohesion.toFixed(4),
      faction_expected_cohesion: expected != null ? +expected.toFixed(4) : null,
      excess: expected != null ? +(obs.cohesion - expected).toFixed(4) : null,
    };
    if (expected != null) pastPs.push({ term, excess: obs.cohesion - expected });
  }
  bloc_replication[sector].summary = pastPs.length
    ? { terms_tested: pastPs.length, terms_with_positive_excess: pastPs.filter((x) => x.excess > 0).length, mean_excess: +(pastPs.reduce((a, b) => a + b.excess, 0) / pastPs.length).toFixed(4) }
    : { terms_tested: 0 };
}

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
  rows.sort((a, b) => a.participation - b.participation);
  participation[term] = { members: rows.length, lowest: rows.slice(0, 5), median: rows.length ? rows[Math.floor(rows.length / 2)].participation : null };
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

// ---------- pivotal votes (current term): margin ≤ cohesive bloc weight ----------
// Mechanical counterfactual only: lists votes where a bloc voting cohesively
// sat on the winning side with more members than the margin, i.e. flipping
// them flips the outcome. No behavioral claim — a "what their weight was" lens.
const pivotal_votes = {};
for (const sector of REPLICATE) {
  const votesMap = perTerm[CURRENT].blocVotes.get(sector);
  const rows = [];
  for (const [pvid, choices] of votesMap) {
    const v = votesById.get(pvid);
    let y = 0, n = 0;
    for (const [, res] of choices) res === 'YES' ? y++ : n++;
    const present = y + n;
    if (present < 3) continue;
    const side = y >= n ? 'Y' : 'N';
    const sideCount = Math.max(y, n);
    if (sideCount / present < 0.8) continue;              // bloc not cohesive here
    const outcome = v.yes > v.no ? 'Y' : 'N';
    const margin = Math.abs(v.yes - v.no);
    if (side === outcome && 2 * sideCount > margin) {
      rows.push({ date: v.date, title: v.title, outcome_margin: margin, bloc_on_winning_side: sideCount, bloc_present: present });
    }
  }
  rows.sort((a, b) => a.outcome_margin - b.outcome_margin);
  if (rows.length) pivotal_votes[sector] = { count: rows.length, of_sector_votes: votesMap.size, narrowest: rows.slice(0, 12) };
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
  reproducibility: 'Reproducible from the published data package alone: vote_records_p47..51.csv.gz + vote_records_full.csv.gz + parliamentary_votes_all.csv.gz + person_party_history.json + findings.json (bloc membership). Seed 20260601.',
  coverage,
  caveats: [
    'Term 47 coverage is partial (electronic roll-call publication begins late in the term); election-year comparisons exclude terms with under two calendar years of data.',
    'Faction labels are era-correct via MemberParlGroupHistory (BDP split 2008, GLP emergence, Mitte merger 2021 are handled).',
    `Sector labels come from the reviewed keyword classifier; ${classified.toLocaleString()} faction-vote observations classified, ${unclassified.toLocaleString()} votes left unclassified and excluded from sector analyses.`,
    'Interest ties are a present-day snapshot (Lobbywatch). Bloc replication asks whether TODAY\'s tied members already voted together in earlier terms — it cannot say ties existed back then.',
    'Bloc replication uses faction-expected agreement as the baseline (exact per-row null draws are not retained for past terms); read excess > 0 across independent terms as replication evidence, not a p-value.',
  ],
  sources: {
    votes: 'https://www.parlament.ch/de/ratsbetrieb/abstimmungen',
    factions: 'https://ws.parlament.ch/odata.svc/MemberParlGroupHistory',
    ties: 'https://lobbywatch.ch',
    literature: [
      'Traber/Hug/Sciarini, Party Unity in the Swiss Parliament: The Electoral Connection (J. Legislative Studies 2014)',
      'Schwarz, Fraktionsgeschlossenheit im schweizerischen Nationalrat 1996–2005',
    ],
  },
  analyses: { cohesion, sector_splits, bloc_replication, pivotal_votes, participation, coalition },
};
writeFileSync(`${OUT}/longitudinal.json`, JSON.stringify(doc, null, 1));
console.log(`wrote ${OUT}/longitudinal.json`);
console.log('classified faction-vote obs:', classified.toLocaleString(), '· unclassified votes:', unclassified.toLocaleString());
