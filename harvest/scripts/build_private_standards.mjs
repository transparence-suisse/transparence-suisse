// Where the state stopped writing the rules.
//
// Swiss law routinely makes PRIVATE standards binding by reference: an article
// says a installation must comply with "SIA 181" or "SN EN 12464", and the
// actual content of that obligation is then written, revised and sold by a
// private association whose members are the regulated industry. Nobody voted
// on it, it is not published in the Systematic Compilation, and reading it
// usually costs money.
//
// This is delegation of law-making, it is entirely legal, and as far as I can
// find nobody has mapped it. The measure needs no statistics: either a legal
// text names a private standard or it does not.
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';

const ENDPOINT = 'https://fedlex.data.admin.ch/sparqlendpoint';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const LIMIT = Number(process.argv.find((a) => a.startsWith('--limit='))?.split('=')[1] ?? 400);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
mkdirSync('db/law-xml', { recursive: true });

async function sparql(query) {
  const r = await fetch(ENDPOINT, {
    method: 'POST',
    headers: { Accept: 'application/sparql-results+json', 'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': UA, Connection: 'close' },
    body: new URLSearchParams({ query }), signal: AbortSignal.timeout(180000),
  });
  if (!r.ok) throw new Error(`SPARQL HTTP ${r.status}`);
  return (await r.json()).results.bindings;
}

// Corpus: CONSOLIDATED law in force (jolux:Consolidation, /eli/cc/ URIs).
// A first attempt scanned the jolux:Act class, which in this dataset resolves
// to Federal Gazette texts (/eli/fga/) — messages and draft acts — and found
// zero standards references in 250 documents. That is a real negative and it
// makes sense: standards are cited in ORDINANCES and technical annexes, not in
// the primary legislation the Gazette carries. Hence this corpus.
const rows = await sparql(`PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?act ?title ?url WHERE {
  ?act a jolux:Consolidation ; jolux:isRealizedBy ?e .
  ?e jolux:language <http://publications.europa.eu/resource/authority/language/DEU> ;
     jolux:title ?title ; jolux:isEmbodiedBy ?m .
  ?m jolux:isExemplifiedBy ?url ; jolux:userFormat ?f .
  FILTER(CONTAINS(STR(?f),"xml"))
  # Exclude international treaties: in the Systematic Compilation their numbers
  # start "0." and they make up most of the corpus. They do not cite Swiss
  # technical standards, and an unfiltered sample is swamped by them — a first
  # pass over 300 arbitrary consolidated acts found exactly one reference
  # because nearly all of them were treaties.
  FILTER(!CONTAINS(STR(?title), "Consolidation: 0."))
} LIMIT ${LIMIT}`);
console.log(`consolidated acts with German XML: ${rows.length}`);

// Private standards bodies whose norms Swiss law makes binding by reference.
// Each is a private association or company, not a public authority.
const BODIES = [
  ['SIA', /\bSIA[- ]?(?:Norm\w*\s*)?\d{2,4}\b/g, 'Schweizerischer Ingenieur- und Architektenverein (private association)'],
  ['SNV/SN', /\bSN(?:[- ]EN)?[- ]?\d{2,6}\b/g, 'Schweizerische Normen-Vereinigung (private association)'],
  ['VSS', /\bVSS[- ]?(?:SN\s*)?\d{3,6}\b/g, 'Verband der Strassen- und Verkehrsfachleute (private association)'],
  ['SVTI', /\bSVTI\b/g, 'Schweizerischer Verein für technische Inspektionen (private association)'],
  ['Suva', /\bSuva[- ]?(?:Regel|Richtlinie|Merkblatt)\w*\s*\d*/gi, 'Suva (public-law insurer issuing binding technical rules)'],
  ['EKAS', /\bEKAS[- ]?(?:Richtlinie)?\s*\d{3,4}\b/g, 'Eidgenössische Koordinationskommission für Arbeitssicherheit'],
  ['ISO', /\bISO(?:\/IEC)?[- ]?\d{3,6}\b/g, 'International Organization for Standardization (private)'],
  ['IEC', /\bIEC[- ]?\d{3,6}\b/g, 'International Electrotechnical Commission (private)'],
  ['EN', /\b(?:DIN[- ])?EN[- ]?\d{3,6}\b/g, 'European standards body CEN/CENELEC (private)'],
];

const hits = [], perBody = {};
let fetched = 0, failed = 0, withRef = 0;
for (const r of rows) {
  const url = r.url.value, title = r.title?.value || '';
  const id = url.split('/').pop().replace(/\.xml$/, '').slice(-80);
  const file = `db/law-xml/${id}.xml`;
  try {
    if (!existsSync(file)) {
      const res = await fetch(url, { headers: { 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(90000) });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      writeFileSync(file, Buffer.from(await res.arrayBuffer()));
      await sleep(250);
    }
    const text = readFileSync(file, 'utf8').replace(/<[^>]*>/g, ' ');
    const found = {};
    for (const [name, re, who] of BODIES) {
      const m = text.match(re);
      if (m?.length) {
        found[name] = [...new Set(m.map((x) => x.replace(/\s+/g, ' ').trim()))].slice(0, 12);
        perBody[name] = (perBody[name] || 0) + 1;
        if (!perBody[`${name}__who`]) perBody[`${name}__who`] = who;
      }
    }
    if (Object.keys(found).length) {
      withRef++;
      hits.push({ act: r.act.value, title: title.slice(0, 160), url, standards_referenced: found });
    }
    fetched++;
  } catch { failed++; }
  process.stdout.write(`\r  acts scanned: ${fetched} · with a private-standard reference: ${withRef} · failed: ${failed}`);
}
console.log();

const bodySummary = BODIES.map(([name, , who]) => ({ body: name, description: who, acts_referencing: perBody[name] || 0 }))
  .filter((b) => b.acts_referencing > 0).sort((a, b) => b.acts_referencing - a.acts_referencing);

const doc = {
  schema: 'evidence-layer/private-standards@1',
  generated_at: new Date().toISOString(),
  question: 'Where does binding Swiss law hand the content of an obligation to a private standards body?',
  why_it_matters: 'A standard made binding by reference has the force of law, but is written and revised by a private association whose members are the regulated industry, is not published in the Systematic Compilation, and usually costs money to read. That is delegated rule-making, and it is invisible to every lobbying register.',
  method: 'Plain text search of German Akoma Ntoso XML from Fedlex for citations of named private standards. No inference: a text either names a standard or it does not.',
  corpus: 'Consolidated federal law in force (jolux:Consolidation, /eli/cc/). A first pass over the Federal Gazette (jolux:Act, /eli/fga/) found zero references in 250 documents — standards are cited in ordinances and technical annexes, not in the Gazette\'s primary legislation.',
  reproducibility: 'Recomputable from the Fedlex SPARQL endpoint and the linked XML; every row carries its act URL.',
  coverage: { acts_scanned: fetched, acts_with_a_reference: withRef, failed, share_with_reference: fetched ? +(withRef / fetched).toFixed(3) : null },
  caveats: [
    'A sample of consolidated acts, not the whole Systematic Compilation; shares describe the sample.',
    'Regex matching finds citations in the form "SIA 181" or "EN 12464" and will miss standards referenced in prose without a number, and may catch a number that is not a standard.',
    'Referencing a standard is normal, often sensible regulatory practice — technical detail belongs with technical bodies. The point is that this delegation is nowhere recorded as influence, not that it is improper.',
    'Suva and EKAS are public-law bodies included for comparison; the private ones are SIA, SNV, VSS, SVTI, ISO, IEC and CEN/CENELEC.',
  ],
  standards_bodies: bodySummary,
  acts: hits.slice(0, 300),
};
writeFileSync('public/data/private_standards.json', JSON.stringify(doc, null, 1));
console.log(`acts scanned ${fetched} · referencing a private standard: ${withRef} (${(100 * withRef / Math.max(fetched, 1)).toFixed(1)}%)`);
for (const b of bodySummary) console.log(`  ${String(b.acts_referencing).padStart(4)} acts → ${b.body.padEnd(7)} ${b.description.slice(0, 56)}`);
