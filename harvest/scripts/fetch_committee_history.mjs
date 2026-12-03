// Fetch committee membership history (MemberCommitteeHistory) — enables
// committee-capture analysis across past terms, not just the current one.
// Small table: plain paging, fresh connection per request.
import { writeFileSync } from 'node:fs';

const ODATA = 'https://ws.parlament.ch/odata.svc';
const UA = 'swiss-lobbyrinth-observatory/0.2 (open research; polite crawler)';
const iso = (d) => (d && /\/Date\((-?\d+)/.test(d)) ? new Date(+RegExp.$1).toISOString().slice(0, 10) : null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const out = [];
for (let skip = 0; ; skip += 1000) {
  const url = `${ODATA}/MemberCommitteeHistory?$filter=Language eq 'DE'&$top=1000&$skip=${skip}&$format=json`;
  const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(40000) });
  if (!r.ok) throw new Error(`HTTP ${r.status} at skip=${skip}`);
  const d = (await r.json()).d;
  const rows = Array.isArray(d) ? d : d.results;
  for (const m of rows) out.push({
    person_number: m.PersonNumber,
    committee: m.CommitteeName || '—',
    abbr: m.Abbreviation || null,
    council: m.CouncilName || null,
    from: iso(m.DateJoining), to: iso(m.DateLeaving),
  });
  if (rows.length < 1000) break;
  await sleep(300);
}
writeFileSync('public/data/person_committee_history.json', JSON.stringify(out, null, 1));
console.log(`wrote ${out.length} committee stints -> public/data/person_committee_history.json`);
