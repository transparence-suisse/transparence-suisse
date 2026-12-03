// Index every document attached to a federal consultation.
//
// This is the acquisition step the whole pre-parliamentary programme depends
// on. The consultation record tells us WHEN and WHO ran a consultation; the
// documents tell us WHAT was proposed, WHO responded and WHAT the state took
// from it. Three document classes matter most:
//
//   Ergebnisbericht  — the state's own summary of the responses, which in the
//                      better-structured cases attributes demands to named
//                      organisations article by article
//   Vernehmlassungsentwurf / Vorentwurf — the draft as it stood BEFORE the
//                      responses, i.e. the counterfactual baseline
//   Adressatenliste / Teilnehmerliste — who was invited, and who answered
//
// jolux chain: document -> isRealizedBy -> Expression (title, language)
//              -> isEmbodiedBy -> Manifestation (isExemplifiedBy = file URL).
import { writeFileSync } from 'node:fs';

const ENDPOINT = 'https://fedlex.data.admin.ch/sparqlendpoint';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const PAGE = 5000;

async function sparql(query) {
  const r = await fetch(ENDPOINT, {
    method: 'POST',
    headers: { Accept: 'application/sparql-results+json', 'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': UA, Connection: 'close' },
    body: new URLSearchParams({ query }),
    signal: AbortSignal.timeout(180000),
  });
  if (!r.ok) throw new Error(`SPARQL HTTP ${r.status}`);
  return (await r.json()).results.bindings;
}

const PREFIX = 'PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>';
const rows = [];
for (let offset = 0; ; offset += PAGE) {
  const b = await sparql(`${PREFIX}
SELECT ?c ?title ?lang ?format ?url WHERE {
  ?c a jolux:Consultation ; jolux:hasSubTask ?s .
  ?s jolux:opinionHasDraftRelatedDocument ?doc .
  ?doc jolux:isRealizedBy ?e .
  ?e jolux:title ?title ; jolux:language ?lang ; jolux:isEmbodiedBy ?m .
  ?m jolux:isExemplifiedBy ?url ; jolux:userFormat ?format .
} LIMIT ${PAGE} OFFSET ${offset}`);
  rows.push(...b);
  process.stdout.write(`\r  consultation documents: ${rows.length}`);
  if (b.length < PAGE) break;
}
console.log();

const v = (x, k) => x[k]?.value ?? null;
const LANG = (u) => (u || '').split('/').pop();      // …/authority/language/DEU
const docs = rows.map((r) => ({
  consultation: v(r, 'c'),
  title: v(r, 'title'),
  language: LANG(v(r, 'lang')),
  format: (v(r, 'format') || '').split('/').pop(),
  url: v(r, 'url'),
}));

// classify the document kind from its title — these are the classes that carry
// evidence, and everything else is procedural furniture
const KIND = [
  ['ergebnisbericht', /ergebnisbericht|rapport sur les r.sultats|rapporto sui risultati|vernehmlassungsergebnis/i],
  ['participants', /adressatenliste|teilnehmer|liste des destinataires|participants|vernehmlassungsadressaten/i],
  ['draft', /vorentwurf|vernehmlassungsentwurf|projet mis en consultation|avamprogetto|entwurf/i],
  ['explanatory', /erl.uternder bericht|erl.uterungen|rapport explicatif|rapporto esplicativo/i],
  ['synoptic', /synopse|synoptisch|tableau synoptique/i],
  ['submissions', /stellungnahme|prise de position|parere/i],
];
for (const d of docs) {
  d.kind = (KIND.find(([, re]) => re.test(d.title || ''))?.[0]) || 'other';
}

const byKind = {};
for (const d of docs) byKind[d.kind] = (byKind[d.kind] || 0) + 1;
const germanEB = docs.filter((d) => d.kind === 'ergebnisbericht' && d.language === 'DEU');

writeFileSync('public/data/consultation_documents.json', JSON.stringify({
  schema: 'evidence-layer/consultation-docs@1',
  generated_at: new Date().toISOString(),
  source: ENDPOINT,
  counts: { documents: docs.length, by_kind: byKind, german_ergebnisberichte: germanEB.length,
            consultations_covered: new Set(docs.map((d) => d.consultation)).size },
  documents: docs,
}, null, 1));

console.log(`indexed ${docs.length} documents across ${new Set(docs.map((d) => d.consultation)).size} consultations`);
for (const [k, n] of Object.entries(byKind).sort((a, b) => b[1] - a[1])) console.log(`  ${k.padEnd(16)} ${n}`);
console.log(`German Ergebnisberichte (the attribution-bearing class): ${germanEB.length}`);
