// Snapshot the OFFICIAL parliamentary register of interests (Interessenbindungen)
// and surface what changed recently.
//
// WHY THE OFFICIAL REGISTER: the project previously derived paid ties from a
// scraped secondary source in which only 3% of rows carried a paid flag, and
// the same role appeared both paid and unpaid. The primary register is the
// legally mandated declaration, carries an explicit Paid boolean, and — the
// part nobody uses — a Modified timestamp on every row. That makes the register
// a live feed rather than a static list.
//
// Each run writes a dated snapshot so true diffs accumulate over time.
//
// CORRECTION — the Modified timestamp is NOT a declaration date. This file
// previously claimed it gave useful timing from the first run. It does not:
// all 1,980 rows carry a timestamp inside the current year, spread over forty
// distinct days with 614 of them on one, which is the signature of periodic
// bulk re-publication by the parliamentary service, not of members declaring
// mandates. Anything built on it — "was this mandate declared just before the
// committee took the file up?" — would have measured the publishing schedule.
// Real timing has to come from diffing snapshots forward, which is what the
// dated snapshots below are for.
import { writeFileSync, mkdirSync, readdirSync, readFileSync } from 'node:fs';

const ODATA = 'https://ws.parlament.ch/odata.svc';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const isoDate = (d) => (d && /\/Date\((-?\d+)/.test(d)) ? new Date(+RegExp.$1).toISOString().slice(0, 10) : null;

async function getAll(entity, filter) {
  const out = [];
  for (let skip = 0; ; skip += 1000) {
    const url = `${ODATA}/${entity}?$filter=${encodeURIComponent(filter)}&$top=1000&$skip=${skip}&$format=json`;
    const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(60000) });
    if (!r.ok) throw new Error(`${entity} HTTP ${r.status}`);
    const d = (await r.json()).d;
    const rows = Array.isArray(d) ? d : d.results;
    out.push(...rows);
    if (rows.length < 1000) break;
    await sleep(300);
  }
  return out;
}

const raw = await getAll('PersonInterest', "Language eq 'DE'");
const rows = raw.map((x) => ({
  person_number: x.PersonNumber,
  name: `${x.FirstName} ${x.LastName}`.trim(),
  interest: x.InterestName,
  paid: x.Paid === true,
  role: x.FunctionInAgencyText || null,
  interest_type: x.InterestTypeText || null,
  modified: isoDate(x.Modified),
})).sort((a, b) => String(b.modified).localeCompare(String(a.modified)));

mkdirSync('db/register-snapshots', { recursive: true });
const today = new Date().toISOString().slice(0, 10);
writeFileSync(`db/register-snapshots/person_interest_${today}.json`, JSON.stringify(rows, null, 1));
writeFileSync('public/data/person_interest.json', JSON.stringify(rows, null, 1));

const paid = rows.filter((r) => r.paid);
console.log(`register: ${rows.length} declarations · ${paid.length} paid · ${new Set(paid.map((r) => r.person_number)).size} members with >=1 paid tie`);

// --- what the Modified field actually is, reported rather than used
const modDates = [...new Set(rows.map((r) => r.modified).filter(Boolean))];
const byDate = new Map();
for (const r of rows) if (r.modified) byDate.set(r.modified, (byDate.get(r.modified) || 0) + 1);
const biggest = [...byDate.entries()].sort((a, b) => b[1] - a[1])[0] || [];
console.log(`Modified timestamps: ${modDates.length} distinct dates across ${rows.length} rows; the largest single day carries ${biggest[1] ?? 0} of them (${biggest[0] ?? '—'}).`);
console.log('  -> this is a re-publication schedule, not a declaration history. Timing comes from snapshot diffs, not from this field.');

// --- true diff against the previous snapshot, when one exists
const snaps = readdirSync('db/register-snapshots').filter((f) => f.endsWith('.json')).sort();
const prevFile = snaps.filter((f) => !f.includes(today)).pop();
if (prevFile) {
  const prev = JSON.parse(readFileSync(`db/register-snapshots/${prevFile}`, 'utf8'));
  const key = (r) => `${r.person_number}|${r.interest}|${r.role}`;
  const before = new Map(prev.map((r) => [key(r), r]));
  const after = new Map(rows.map((r) => [key(r), r]));
  const added = [...after.values()].filter((r) => !before.has(key(r)));
  const removed = [...before.values()].filter((r) => !after.has(key(r)));
  const repaid = [...after.values()].filter((r) => before.get(key(r)) && before.get(key(r)).paid !== r.paid);
  console.log(`\ndiff vs ${prevFile}: +${added.length} added · -${removed.length} removed · ${repaid.length} paid-status changes`);
  writeFileSync('public/data/register_changes.json', JSON.stringify({
    schema: 'evidence-layer/register-changes@1', compared: [prevFile, `person_interest_${today}.json`],
    generated_at: new Date().toISOString(), added, removed, paid_status_changed: repaid,
    source: 'https://ws.parlament.ch/odata.svc/PersonInterest',
  }, null, 1));
} else {
  console.log('\n(first snapshot — real diffs begin with the next run)');
}
