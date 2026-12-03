// Harvest the federal consultation (Vernehmlassung) record from Fedlex.
//
// WHY THIS EXISTS: Swiss decisions are settled in the pre-parliamentary phase,
// not on the chamber floor. Our own vote analysis established that 97.9% of
// National Council votes are predicted by party alone — the floor ratifies, it
// does not decide. This harvester builds the layer where deciding happens.
//
// Fedlex publishes consultations as linked data (jolux ontology, Luxembourg's
// vocabulary reused by Switzerland). One consultation carries sub-tasks that
// hold the actual dates, the institution in charge, and the documents; the
// consultation itself carries the links to the legal acts it fed into.
import { writeFileSync } from 'node:fs';

const ENDPOINT = 'https://fedlex.data.admin.ch/sparqlendpoint';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const PAGE = 1000;

async function sparql(query) {
  const r = await fetch(ENDPOINT, {
    method: 'POST',
    headers: {
      Accept: 'application/sparql-results+json',
      'Content-Type': 'application/x-www-form-urlencoded',
      'User-Agent': UA,
      Connection: 'close',
    },
    body: new URLSearchParams({ query }),
    signal: AbortSignal.timeout(120000),
  });
  if (!r.ok) throw new Error(`SPARQL HTTP ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return (await r.json()).results.bindings;
}

const PREFIX = `PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>`;

// ---- 1. consultations with their sub-task windows and responsible institution
const rows = [];
for (let offset = 0; ; offset += PAGE) {
  const b = await sparql(`${PREFIX}
SELECT ?c ?id ?title ?start ?end ?inst ?instLabel ?status WHERE {
  ?c a jolux:Consultation ; jolux:hasSubTask ?s .
  OPTIONAL { ?c jolux:eventId ?id }
  OPTIONAL { ?c jolux:eventTitle ?title FILTER(LANG(?title)="de") }
  OPTIONAL { ?c jolux:consultationStatus ?status }
  OPTIONAL { ?s jolux:eventStartDate ?start }
  OPTIONAL { ?s jolux:eventEndDate ?end }
  OPTIONAL { ?s jolux:institutionInChargeOfTheEvent ?inst
             OPTIONAL { ?inst skos:prefLabel ?instLabel FILTER(LANG(?instLabel)="de") } }
} LIMIT ${PAGE} OFFSET ${offset}`);
  rows.push(...b);
  process.stdout.write(`\r  consultation rows: ${rows.length}`);
  if (b.length < PAGE) break;
}
console.log();

// ---- 2. links from consultations to the legal acts they fed into
const actRows = [];
for (let offset = 0; ; offset += PAGE) {
  const b = await sparql(`${PREFIX}
SELECT ?c ?act WHERE { ?c a jolux:Consultation ; jolux:foreseenImpactToLegalResource ?act }
LIMIT ${PAGE} OFFSET ${offset}`);
  actRows.push(...b);
  process.stdout.write(`\r  act links: ${actRows.length}`);
  if (b.length < PAGE) break;
}
console.log();

// ---- 3. fold sub-task rows into one record per consultation
const byC = new Map();
const v = (x, k) => x[k]?.value ?? null;
for (const r of rows) {
  const uri = v(r, 'c');
  if (!byC.has(uri)) byC.set(uri, {
    uri, event_id: v(r, 'id'), title_de: v(r, 'title'), status: v(r, 'status'),
    start: null, end: null, institutions: new Set(), acts: [],
  });
  const c = byC.get(uri);
  c.event_id ??= v(r, 'id'); c.title_de ??= v(r, 'title'); c.status ??= v(r, 'status');
  const s = v(r, 'start')?.slice(0, 10), e = v(r, 'end')?.slice(0, 10);
  // a consultation can carry several sub-tasks (phases): take the outer window
  if (s && (!c.start || s < c.start)) c.start = s;
  if (e && (!c.end || e > c.end)) c.end = e;
  const label = v(r, 'instLabel') || v(r, 'inst');
  if (label) c.institutions.add(label);
}
for (const r of actRows) {
  const c = byC.get(v(r, 'c'));
  if (c) c.acts.push(v(r, 'act'));
}

const out = [...byC.values()].map((c) => ({
  ...c,
  institutions: [...c.institutions],
  duration_days: c.start && c.end
    ? Math.round((Date.parse(c.end) - Date.parse(c.start)) / 86400000) : null,
}));
out.sort((a, b) => String(b.start).localeCompare(String(a.start)));

writeFileSync('public/data/consultations.json', JSON.stringify(out, null, 1));
const withDates = out.filter((c) => c.duration_days != null);
console.log(`wrote ${out.length} consultations -> public/data/consultations.json`);
console.log(`  with a dated window: ${withDates.length} · with act links: ${out.filter((c) => c.acts.length).length}`);
