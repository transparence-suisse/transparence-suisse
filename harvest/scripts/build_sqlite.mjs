// Build the LOCAL historical database (db/swisslobby.sqlite) — full National
// Council roll-call history (periods 47–52, ~20 years) plus everything the JSON
// bundle has. Feeds future LONGITUDINAL findings (career-length tie↔vote
// trajectories) and is directly loadable in Datasette for exploration.
//
// Usage: node scripts/build_sqlite.mjs [--from 47] [--to 52] [--resume] [--delay ms]
//   --resume  continue an interrupted history load. Progress is banked PER
//             SESSION (atomic commits, ~5-30k records each), so every API
//             quota window makes permanent progress and nothing refetches.
//   See scripts/grind_history.sh for the unattended multi-window loop.
import Database from 'better-sqlite3';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, mkdirSync } from 'node:fs';

const ODATA = 'https://ws.parlament.ch/odata.svc';
const DB_PATH = 'db/swisslobby.sqlite';
const arg = (k, d) => { const i = process.argv.indexOf(k); return i >= 0 ? Number(process.argv[i + 1]) : d; };
const FROM = arg('--from', 47), TO = arg('--to', 52);

const det = (...p) => { const h = createHash('sha1').update(p.join('|')).digest('hex'); return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`; };
const RES = { Ja: 'YES', Nein: 'NO', Enthaltung: 'ABSTAIN' };
const iso = (d) => (d && /\/Date\((-?\d+)\)/.test(d)) ? new Date(+RegExp.$1).toISOString() : null;
const polId = (pn) => det('pol', pn);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const DELAY = arg('--delay', 300);          // be polite: pause between requests
const CONC = Math.max(1, +arg('--conc', 4)); // ballot fetches in flight per session
const UA = 'swiss-lobbyrinth-observatory/0.2 (open research; polite crawler)';
async function getJson(url, tries = 4, timeoutMs = 40000) { // Akamai 504s at ~33s — waiting longer is pointless
  let why = 'unknown';
  for (let i = 0; i < tries; i++) {
    try {
      // Connection: close — the server enforces a byte budget PER KEPT-ALIVE
      // CONNECTION (requests beyond it stall/truncate). undici's pooling reused
      // poisoned connections; a fresh connection per request never hits it.
      const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(timeoutMs) });
      if (r.ok) { const d = (await r.json()).d; await sleep(DELAY); return Array.isArray(d) ? d : d.results; }
      const body = (await r.text().catch(() => '')).replace(/\s+/g, ' ').slice(0, 300);
      why = `HTTP ${r.status} · ${body}`;
      if (r.status >= 400 && r.status < 500 && r.status !== 429) break; // request bug — retrying won't help
    } catch (e) { why = e.name === 'TimeoutError' ? 'timeout — response too slow (quota bandwidth-choke?)' : `${e.name}: ${e.message}`; }
    await sleep(2000 * (i + 1));             // exponential backoff on failure
  }
  console.warn(`    getJson gave up — ${why}\n    url: ${url}`);
  return null;
}

mkdirSync('db', { recursive: true });
const db = new Database(DB_PATH);
db.pragma('journal_mode = WAL');
db.pragma('synchronous = NORMAL');

// ---- 1. import the current JSON bundle as (id, politician_id, data) tables ----
for (const f of readdirSync('public/data')) {
  if (!f.endsWith('.json') || f === '_meta.json') continue;
  const name = f.slice(0, -5);
  const rows = JSON.parse(readFileSync(`public/data/${f}`, 'utf8'));
  db.exec(`DROP TABLE IF EXISTS "${name}"`);
  db.exec(`CREATE TABLE "${name}" (id TEXT, politician_id TEXT, data TEXT)`);
  if (Array.isArray(rows) && rows.length) {
    const ins = db.prepare(`INSERT INTO "${name}" (id, politician_id, data) VALUES (?,?,?)`);
    db.transaction((rs) => { for (const r of rs) ins.run(r.id ?? null, r.politician_id ?? null, JSON.stringify(r)); })(rows);
  }
  db.exec(`CREATE INDEX IF NOT EXISTS "ix_${name}_id" ON "${name}"(id)`);
  db.exec(`CREATE INDEX IF NOT EXISTS "ix_${name}_pid" ON "${name}"(politician_id)`);
}
const currentPN = new Set(JSON.parse(readFileSync('public/data/politicians.json', 'utf8')).map((p) => p.person_number));

// --no-history: build the DB from the current JSON bundle only (no API fetch).
// Useful to bring the local-server pipeline up instantly; run without the flag
// to load the full multi-period roll-call history from parlament.ch.
if (process.argv.includes('--no-history')) {
  db.exec(`CREATE TABLE IF NOT EXISTS _meta (k TEXT, v TEXT)`);
  db.prepare(`INSERT INTO _meta VALUES ('built_at', ?)`).run(new Date().toISOString());
  db.prepare(`INSERT INTO _meta VALUES ('mode', 'no-history')`).run();
  console.log(JSON.stringify({ mode: 'no-history', tables: readdirSync('public/data').filter((f) => f.endsWith('.json') && f !== '_meta.json').length }, null, 2));
  db.close();
  process.exit(0);
}

// ---- 2. stream the full Voting history into a typed vote_records table ----
// The fetch is API-throttle-bound (hours for the full history), so progress is
// checkpointed per period: the in-memory aggregates are flushed to staging
// tables after each completed period, and --resume rehydrates them and picks
// up at the next period instead of restarting the whole download.
// --redo implies resume semantics: BOTH must bypass the fresh-start path below,
// which drops vote_records_full and clears staging. (Lesson learned the hard
// way: a --redo run without this guard destroyed a completed 248k-row load.)
const RESUME = process.argv.includes('--resume') || process.argv.indexOf('--redo') >= 0;
db.exec(`CREATE TABLE IF NOT EXISTS _checkpoint (k TEXT PRIMARY KEY, v TEXT)`);
db.exec(`CREATE TABLE IF NOT EXISTS stage_votes_meta (pvid TEXT PRIMARY KEY, json TEXT)`);
db.exec(`CREATE TABLE IF NOT EXISTS stage_people (pn INT PRIMARY KEY, json TEXT)`);
db.exec(`CREATE TABLE IF NOT EXISTS stage_party_tally (k TEXT PRIMARY KEY, yes INT, no INT)`);
if (!RESUME) {
  db.exec(`DROP TABLE IF EXISTS vote_records_full`);
  db.exec(`DELETE FROM _checkpoint; DELETE FROM stage_votes_meta; DELETE FROM stage_people; DELETE FROM stage_party_tally;`);
}
db.exec(`CREATE TABLE IF NOT EXISTS vote_records_full (id TEXT, politician_id TEXT, parliamentary_vote_id TEXT, vote_result TEXT, period INT, created_at TEXT)`);
const insVR = db.prepare(`INSERT INTO vote_records_full VALUES (?,?,?,?,?,?)`);

const votesMeta = new Map();   // pvid -> {id, vote_id, title_de, vote_date, policy_area, period, yes, no}
const people = new Map();      // pn -> {first,last,party,canton, periods:Set}
const partyTally = new Map();  // `${party}|${pvid}` -> {yes,no}
let totalRecords = 0;
let aborted = false; // set when a period trips the throttle floor

let doneThrough = FROM - 1;
if (RESUME) {
  const cp = db.prepare(`SELECT v FROM _checkpoint WHERE k = 'done_through_period'`).get();
  if (cp) {
    doneThrough = Number(cp.v);
    // Sessions are committed atomically, so ALL banked rows are integral —
    // never delete on resume; just rehydrate the aggregates.
    for (const r of db.prepare(`SELECT json FROM stage_votes_meta`).iterate()) { const m = JSON.parse(r.json); votesMeta.set(m.id, m); }
    for (const r of db.prepare(`SELECT pn, json FROM stage_people`).iterate()) { const p = JSON.parse(r.json); p.periods = new Set(p.periods); people.set(r.pn, p); }
    for (const r of db.prepare(`SELECT k, yes, no FROM stage_party_tally`).iterate()) partyTally.set(r.k, { yes: r.yes, no: r.no });
    totalRecords = db.prepare(`SELECT COUNT(*) AS n FROM vote_records_full`).get().n;
    console.log(`Resuming: ${totalRecords.toLocaleString()} records banked, ${votesMeta.size.toLocaleString()} votes, ${people.size} people rehydrated`);
  } else {
    console.log('--resume given but no checkpoint found — starting fresh (banked sessions, if any, are kept).');
  }
}

const upVM = db.prepare(`INSERT OR REPLACE INTO stage_votes_meta VALUES (?,?)`);
const upPP = db.prepare(`INSERT OR REPLACE INTO stage_people VALUES (?,?)`);
const upPT = db.prepare(`INSERT OR REPLACE INTO stage_party_tally VALUES (?,?,?)`);

// SESSION-LEVEL banking (the throttle-quota lesson, third iteration): the API's
// quota window (~80-250k records) can be SMALLER than a period (~400k), so
// period-level all-or-nothing could stall forever. A session (~5-30k records)
// is the natural fetch unit: each completed session is committed atomically
// (rows + aggregate deltas + done-mark in ONE transaction) and never refetched.
// getJson distinguishes null (throttle/outage → abort the run cleanly) from []
// (genuinely empty/end of session → fine) — conflating those was the original
// silent-zero bug.
db.exec(`CREATE TABLE IF NOT EXISTS stage_done_sessions (session INTEGER PRIMARY KEY)`);
if (!RESUME) db.exec(`DELETE FROM stage_done_sessions`);
const doneSessions = new Set(db.prepare(`SELECT session FROM stage_done_sessions`).all().map((r) => r.session));
// Migration from the old period-level scheme: periods checkpointed as done
// have all their sessions banked.
for (let p = FROM; p <= doneThrough; p++) for (let s = 1; s <= 30; s++) doneSessions.add(p * 100 + s);
const markSession = db.prepare(`INSERT OR REPLACE INTO stage_done_sessions VALUES (?)`);

outer:
for (let period = FROM; period <= TO; period++) {
  let pNew = 0;
  for (let s = 1; s <= 30; s++) {
    const session = period * 100 + s;
    if (doneSessions.has(session)) continue;

    // Vote-driven fetch — stop scanning an ID space nobody indexed for us.
    // Sessions do NOT own contiguous ID ranges, so the ID-window walk marked
    // sessions done with 0 rows whenever their rows lived past the empty-
    // window cutoff (silent data loss, caught 2026-07-14). The small Vote
    // table lists a session's ballots exactly (an empty session is ONE cheap
    // request, definitively empty), and each ballot's ~200 person-rows come
    // by exact IdVote match in ~0.2s: one page, no scans, nothing left for
    // the origin to choke on. Fetch whole session to memory, commit atomically.
    const ballots = await getJson(`${ODATA}/Vote?$filter=Language eq 'DE' and IdSession eq ${session}&$top=1000&$format=json`);
    let failed = ballots === null;
    if (!failed && ballots.length >= 1000) throw new Error(`session ${session}: ballot list hit $top — raise the cap`);
    const sessionRows = [];
    if (!failed && ballots.length) {
      // Small worker pool: each ballot is a ~0.2s indexed lookup, so a few in
      // flight is browser-tab-level load, not a crawl. Order doesn't matter —
      // rows key on (person, vote) and aggregates are commutative.
      let next = 0, bad = false;
      const worker = async () => {
        while (!bad) {
          const b = ballots[next++]; if (!b) return;
          const rows = await getJson(`${ODATA}/Voting?$filter=Language eq 'DE' and IdVote eq ${b.ID}&$top=1000&$format=json`, 2, 40000);
          if (rows === null) { bad = true; return; } // named failure already logged
          if (rows.length >= 1000) throw new Error(`ballot ${b.ID}: voter rows hit $top — raise the cap`);
          sessionRows.push(...rows);
        }
      };
      await Promise.all(Array.from({ length: Math.min(CONC, ballots.length) }, worker));
      failed = bad;
    }
    if (failed) {
      aborted = true;
      console.warn(`  session ${session}: API stonewalled — stopping cleanly. `
        + `${totalRecords.toLocaleString()} records banked; --resume continues here.`);
      break outer;
    }

    // Commit the session atomically: rows + touched aggregates + done-mark.
    let sNew = 0;
    const touchedPvids = new Set(), touchedPns = new Set(), touchedKeys = new Set();
    db.transaction(() => {
      for (const v of sessionRows) {
        const pn = v.PersonNumber; if (!pn) continue;
        const pid = polId(pn);
        const pvid = det('v', v.IdVote);
        const res = RES[v.DecisionText] || 'ABSENT';
        if (!votesMeta.has(pvid)) votesMeta.set(pvid, {
          id: pvid, vote_id: String(v.RegistrationNumber),
          title_de: v.BusinessTitle || v.BillTitle || v.Subject || 'Vote',
          vote_date: iso(v.VoteEnd), policy_area: v.Subject || '', period, yes: 0, no: 0,
        });
        const m = votesMeta.get(pvid);
        const prt = v.ParlGroupNameAbbreviation || v.ParlGroupCode || '—';
        if (!people.has(pn)) people.set(pn, { first: v.FirstName, last: v.LastName, party: prt, canton: v.CantonAbbreviation || v.CantonName || '', periods: new Set() });
        people.get(pn).periods.add(period); people.get(pn).party = prt;
        touchedPvids.add(pvid); touchedPns.add(pn);
        if (res === 'YES') m.yes++; else if (res === 'NO') m.no++;
        if (res !== 'ABSENT') {
          insVR.run(`${pid}-${pvid}`, pid, pvid, res, period, m.vote_date);
          if (res === 'YES' || res === 'NO') {
            const k = `${prt}|${pvid}`;
            if (!partyTally.has(k)) partyTally.set(k, { yes: 0, no: 0 });
            partyTally.get(k)[res === 'YES' ? 'yes' : 'no']++;
            touchedKeys.add(k);
          }
          totalRecords++; pNew++; sNew++;
        }
      }
      // Persist only what this session touched — resume-safe aggregates.
      for (const pvid of touchedPvids) upVM.run(pvid, JSON.stringify(votesMeta.get(pvid)));
      for (const pn of touchedPns) { const p = people.get(pn); upPP.run(pn, JSON.stringify({ ...p, periods: [...p.periods] })); }
      for (const k of touchedKeys) { const t = partyTally.get(k); upPT.run(k, t.yes, t.no); }
      markSession.run(session);
    })();
    doneSessions.add(session);
    if (sNew > 0) console.log(`  session ${session}: ${sNew.toLocaleString()} records (running ${totalRecords.toLocaleString()}) — banked`);
  }
  if (pNew > 0) console.log(`  period ${period}: +${pNew.toLocaleString()} this run`);
  db.prepare(`INSERT OR REPLACE INTO _checkpoint VALUES ('done_through_period', ?)`).run(String(period));
}

// ---- 3. party-loyalty per (person, period) via a streaming cursor over vote_records ----
const polParty = new Map([...people].map(([pn, v]) => [polId(pn), v.party]));
const loyalty = new Map(); // `${pid}|${period}` -> {aligned,total}
for (const r of db.prepare(`SELECT politician_id, parliamentary_vote_id, vote_result, period FROM vote_records_full WHERE vote_result IN ('YES','NO')`).iterate()) {
  const prt = polParty.get(r.politician_id); if (!prt) continue;
  const t = partyTally.get(`${prt}|${r.parliamentary_vote_id}`); if (!t) continue;
  const maj = t.yes >= t.no ? 'YES' : 'NO';
  const k = `${r.politician_id}|${r.period}`;
  if (!loyalty.has(k)) loyalty.set(k, { aligned: 0, total: 0 });
  const L = loyalty.get(k); L.total++; if (r.vote_result === maj) L.aligned++;
}
const PERIOD_LABEL = { 47: '2003–07', 48: '2007–11', 49: '2011–15', 50: '2015–19', 51: '2019–23', 52: '2023–' };

// ---- 4. (re)build the history-backed tables, replacing the JSON versions ----
function rebuild(name, rows) {
  db.exec(`DROP TABLE IF EXISTS "${name}"`);
  db.exec(`CREATE TABLE "${name}" (id TEXT, politician_id TEXT, data TEXT)`);
  if (rows.length) {
    const ins = db.prepare(`INSERT INTO "${name}" (id, politician_id, data) VALUES (?,?,?)`);
    db.transaction((rs) => { for (const r of rs) ins.run(r.id ?? null, r.politician_id ?? null, JSON.stringify(r)); })(rows);
  }
  db.exec(`CREATE INDEX IF NOT EXISTS "ix_${name}_id" ON "${name}"(id)`);
  db.exec(`CREATE INDEX IF NOT EXISTS "ix_${name}_pid" ON "${name}"(politician_id)`);
}

// politicians: current 254 (kept as-is) + historical ex-members
const currentPolRows = JSON.parse(readFileSync('public/data/politicians.json', 'utf8'));
const histPolRows = [...people].filter(([pn]) => !currentPN.has(pn)).map(([pn, v]) => ({
  id: polId(pn), person_number: pn, first_name: v.first, last_name: v.last,
  full_name: `${v.first} ${v.last}`, party: v.party, chamber: 'National Council',
  canton: v.canton, is_active: false, birth_year: null, gender: null,
  bio_summary: null, parliamentary_id: `PN-${pn}`,
  terms: [...v.periods].sort().map((p) => PERIOD_LABEL[p] || p),
}));
rebuild('politicians', [...currentPolRows, ...histPolRows]);

rebuild('parliamentary_votes', [...votesMeta.values()].map((m) => ({
  id: m.id, vote_id: m.vote_id, title_de: m.title_de, vote_date: m.vote_date,
  policy_area: m.policy_area, period: m.period, result: m.yes >= m.no ? 'Angenommen' : 'Abgelehnt',
  yes_count: m.yes, no_count: m.no,
})));

// mp_voting_history: all periods for everyone who ever sat
const histByPid = new Map();
for (const [k, L] of loyalty) {
  const [pid, period] = k.split('|');
  if (!histByPid.has(pid)) histByPid.set(pid, []);
  histByPid.get(pid).push({ period: PERIOD_LABEL[period] || period, votes: L.total, loyalty: L.total ? Math.round((L.aligned / L.total) * 100) : null });
}
const allPol = new Map([...currentPolRows, ...histPolRows].map((p) => [p.id, p]));
rebuild('mp_voting_history', [...histByPid].map(([pid, periods]) => ({
  id: pid, politician_id: pid, full_name: allPol.get(pid)?.full_name || pid,
  party: allPol.get(pid)?.party || '', periods: periods.sort((a, b) => String(a.period).localeCompare(String(b.period))),
})));

// vote_records: convert the typed table into the (id, politician_id, data) shape the server expects
db.exec(`DROP TABLE IF EXISTS vote_records`);
db.exec(`CREATE TABLE vote_records (id TEXT, politician_id TEXT, parliamentary_vote_id TEXT, vote_result TEXT, period INT, created_at TEXT, data TEXT)`);
db.exec(`INSERT INTO vote_records SELECT id, politician_id, parliamentary_vote_id, vote_result, period, created_at,
  json_object('id',id,'politician_id',politician_id,'parliamentary_vote_id',parliamentary_vote_id,'vote_result',vote_result,'created_at',created_at) FROM vote_records_full`);
db.exec(`CREATE INDEX IF NOT EXISTS ix_vr_pid ON vote_records(politician_id)`);
db.exec(`CREATE INDEX IF NOT EXISTS ix_vr_vote ON vote_records(parliamentary_vote_id)`);

if (aborted) {
  // Throttled stop: KEEP vote_records_full + staging + checkpoint so --resume
  // can continue after a cooldown. The converted vote_records above is still
  // usable (it just covers the completed periods).
  console.warn('Stopped early (throttle floor). Resume state preserved — run with --resume after a cooldown.');
} else {
  // Build finished — clear the resume state so a stale --resume can't re-enter
  // post-processing against an already-converted (dropped) vote_records_full.
  db.exec(`DROP TABLE vote_records_full`);
  db.exec(`DELETE FROM _checkpoint; DROP TABLE IF EXISTS stage_votes_meta; DROP TABLE IF EXISTS stage_people; DROP TABLE IF EXISTS stage_party_tally; DROP TABLE IF EXISTS stage_done_sessions;`);
}

db.exec(`CREATE TABLE IF NOT EXISTS _meta (k TEXT, v TEXT)`);
db.prepare(`INSERT INTO _meta VALUES ('built_at', ?)`).run(new Date().toISOString());
console.log(JSON.stringify({
  vote_records: db.prepare('SELECT count(*) c FROM vote_records').get().c,
  parliamentary_votes: votesMeta.size,
  politicians_total: allPol.size, ex_members: histPolRows.length,
  mp_voting_history: histByPid.size, periods: `${FROM}–${TO}`,
}, null, 2));
db.close();
