// Fetch official names, councils and membership periods for every PersonNumber
// that appears in person_party_history.json, person_committee_history.json or
// scripts/data/wikidata_spine.json. Those files carry bare PersonNumbers; this
// supplies the missing names so former members can be anchored by name+period.
//
// Source: Swiss Parliament OData, entity set MemberCouncilHistory (one row per
// council stint), German rows only. Only office-holder facts are kept.
// Responses are cached under ../build/cache/parlament/ (gitignored build/).
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, '..');
const CACHE = join(ROOT, '..', 'build', 'cache', 'parlament');
const OUT = join(ROOT, 'public', 'data', 'former_members.json');
const ODATA = 'https://ws.parlament.ch/odata.svc';
const UA = 'swiss-lobbyrinth-observatory/0.2 (open research; polite crawler)';
const PAGE = 500;
const SELECT = ['PersonNumber', 'FirstName', 'LastName', 'OfficialName', 'CouncilName', 'CantonAbbreviation',
  'ParlGroupAbbreviation', 'ParlGroupName', 'DateJoining', 'DateLeaving'].join(',');
const iso = (d) => (d && /\/Date\((-?\d+)/.test(d)) ? new Date(+RegExp.$1).toISOString().slice(0, 10) : null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const readJson = (p) => JSON.parse(readFileSync(p, 'utf8'));

async function page(skip) {
  const f = join(CACHE, `MemberCouncilHistory_DE_${PAGE}_${skip}.json`);
  if (existsSync(f)) return readJson(f);
  const url = `${ODATA}/MemberCouncilHistory?$filter=${encodeURIComponent("Language eq 'DE'")}`
    + `&$select=${SELECT}&$orderby=PersonNumber,DateJoining&$top=${PAGE}&$skip=${skip}&$format=json`;
  for (let attempt = 1; ; attempt++) {
    try {
      const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA }, signal: AbortSignal.timeout(60000) });
      if (!r.ok) throw new Error(`HTTP ${r.status} at skip=${skip}`);
      const d = (await r.json()).d;
      const rows = Array.isArray(d) ? d : d.results;
      mkdirSync(CACHE, { recursive: true });
      writeFileSync(f, JSON.stringify(rows));
      await sleep(400);
      return rows;
    } catch (e) {
      if (attempt >= 4) throw e;
      await sleep(2000 * attempt);
    }
  }
}

const wanted = new Set([
  ...readJson(join(ROOT, 'public/data/person_party_history.json')).map((r) => r.person_number),
  ...readJson(join(ROOT, 'public/data/person_committee_history.json')).map((r) => r.person_number),
  ...Object.keys(readJson(join(ROOT, 'scripts/data/wikidata_spine.json')).spine).map(Number),
]);

const rows = [];
for (let skip = 0; ; skip += PAGE) {
  const p = await page(skip);
  rows.push(...p);
  if (p.length < PAGE) break;
}

const members = rows.filter((m) => wanted.has(m.PersonNumber)).map((m) => ({
  person_number: m.PersonNumber,
  name: m.OfficialName || `${m.LastName} ${m.FirstName}`,
  first_name: m.FirstName || '',
  last_name: m.LastName || '',
  council: m.CouncilName || null,
  canton: m.CantonAbbreviation || null,
  faction: m.ParlGroupAbbreviation || m.ParlGroupName || null,
  from: iso(m.DateJoining),
  to: iso(m.DateLeaving),
})).sort((a, b) => a.person_number - b.person_number || String(a.from).localeCompare(String(b.from)));

const named = new Set(members.map((m) => m.person_number));
const out = {
  schema: 'evidence-layer/former-members@1',
  generated_at: new Date().toISOString(),
  question: 'Which official name, council and membership period belongs to each PersonNumber that appears in the faction history, committee history or Wikidata spine?',
  why_this_is_not_otherwise_available: 'The history files carry bare PersonNumbers with periods and no names, so a former member named in an archived pass register cannot be tied to a number.',
  source: { odata: `${ODATA}/MemberCouncilHistory`, filter: "Language eq 'DE'", fields: SELECT.split(',') },
  coverage: {
    person_numbers_requested: wanted.size,
    person_numbers_named: named.size,
    person_numbers_without_a_row: wanted.size - named.size,
    council_stints: members.length,
  },
  caveats: ['One row per council stint; a person who sat in both councils has several rows.', 'Only office-holder facts are kept: name, PersonNumber, council, canton, faction, period.'],
  reproducibility: 'Recomputable with `node scripts/fetch_former_members.mjs` from the OData service; the requested PersonNumbers come from public/data/person_party_history.json, public/data/person_committee_history.json and scripts/data/wikidata_spine.json.',
  members,
};
writeFileSync(OUT, JSON.stringify(out, null, 1));
console.log(`wrote ${members.length} stints for ${named.size}/${wanted.size} PersonNumbers -> public/data/former_members.json`);
