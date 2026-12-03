// Fetch the canonical person spine from Wikidata (ADR-0005 / COMPOSITION.md):
// P1307 = Swiss parliament ID, P8474 = lobbywatch.ch MP ID. Wikidata is the
// community-maintained join layer between parlament.ch, Lobbywatch and the rest
// of the linked-data world (eCH-0294 recommends Wikidata IDs for political
// actors). We cache the mapping and patch politicians.json with wikidata_qid +
// lobbywatch_id — run AFTER a data refresh (the Actions workflow chains it).
import { readFileSync, writeFileSync } from 'node:fs';

const SPARQL = `SELECT ?item ?parlId ?lwId WHERE {
  ?item wdt:P1307 ?parlId .
  OPTIONAL { ?item wdt:P8474 ?lwId }
}`;

const url = 'https://query.wikidata.org/sparql?format=json&query=' + encodeURIComponent(SPARQL);
const res = await fetch(url, { headers: { 'User-Agent': 'swiss-lobbyrinth-observatory/0.1 (evidence pipeline; contact via repo)' , Accept: 'application/sparql-results+json' } });
if (!res.ok) { console.error(`Wikidata SPARQL failed: HTTP ${res.status}`); process.exit(1); }
const rows = (await res.json()).results.bindings;

// parlId -> { qid, lobbywatch_id } (keep first-seen; duplicates are rare data bugs)
const spine = {};
for (const r of rows) {
  const parlId = r.parlId.value.trim();
  if (!spine[parlId]) spine[parlId] = {
    wikidata_qid: r.item.value.replace('http://www.wikidata.org/entity/', ''),
    lobbywatch_id: r.lwId ? r.lwId.value : null,
  };
}
writeFileSync('scripts/data/wikidata_spine.json', JSON.stringify({
  _meta: { fetched_at: new Date().toISOString(), source: 'https://query.wikidata.org (P1307, P8474)', rows: Object.keys(spine).length },
  spine,
}, null, 1) + '\n');

// Patch politicians.json in place.
const polPath = 'public/data/politicians.json';
const politicians = JSON.parse(readFileSync(polPath, 'utf8'));
let matched = 0, withLw = 0;
for (const p of politicians) {
  const s = spine[String(p.person_number)];
  if (s) {
    p.wikidata_qid = s.wikidata_qid;
    p.lobbywatch_id = s.lobbywatch_id;
    matched++; if (s.lobbywatch_id) withLw++;
  } else {
    p.wikidata_qid = null;
    p.lobbywatch_id = null;
  }
}
writeFileSync(polPath, JSON.stringify(politicians, null, 2) + '\n');
console.log(`Wikidata spine: ${Object.keys(spine).length} MPs in Wikidata; matched ${matched}/${politicians.length} current MPs (${withLw} with Lobbywatch IDs).`);
if (matched / politicians.length < 0.9) console.warn('WARNING: match rate < 90% — check whether P1307 format matches person_number.');
