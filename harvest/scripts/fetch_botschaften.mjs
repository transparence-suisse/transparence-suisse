// The Federal Council's messages to parliament — and the pre-draft they admit to.
//
// THE GAP THIS EXISTS FOR. Transparency International Switzerland's 2019 report
// identifies the administration's Vorentwurf as the stage where lobbying is most
// effective and least visible: external actors join "internal working groups"
// for which no rules, no register and — in the report's words — no overview
// anywhere in the federal administration exist.
//
// But the report also records where such participation IS disclosed, when it is
// disclosed at all: in the Federal Council's message to parliament. Its example
// is three sentences inside a 65-page message on the Lawyers Act, naming the bar
// association's seat on the internal drafting commission.
//
// So the register that does not exist can be partially reconstructed — by
// reading the messages. 6,858 of them are published on Fedlex as HTML. Nobody
// reads them for this.
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const ENDPOINT = 'https://fedlex.data.admin.ch/sparqlendpoint';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const LIMIT = +(process.argv.find((a) => a.startsWith('--limit='))?.split('=')[1] || 400);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
mkdirSync('db/botschaften', { recursive: true });

const QUERY = `PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?act ?date ?title ?file WHERE {
  ?act a jolux:Act ; jolux:typeDocument <https://fedlex.data.admin.ch/vocabulary/resource-type/23> .
  OPTIONAL { ?act jolux:dateDocument ?date }
  ?act jolux:isRealizedBy ?expr .
  ?expr jolux:language <http://publications.europa.eu/resource/authority/language/DEU> ;
        jolux:title ?title ;
        jolux:isEmbodiedBy ?manif .
  ?manif jolux:isExemplifiedBy ?file .
  FILTER(CONTAINS(STR(?file), '/html/'))
}
ORDER BY DESC(?date)`;

async function sparql(query) {
  const r = await fetch(ENDPOINT, {
    method: 'POST',
    headers: { Accept: 'application/sparql-results+json', 'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': UA },
    body: new URLSearchParams({ query }),
    signal: AbortSignal.timeout(300000),
  });
  if (!r.ok) throw new Error(`SPARQL HTTP ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return (await r.json()).results.bindings;
}

const INDEX = 'db/botschaften/index.json';
let index;
if (existsSync(INDEX)) {
  index = JSON.parse(readFileSync(INDEX, 'utf8'));
  console.log(`index: ${index.length} messages (cached)`);
} else {
  const rows = await sparql(QUERY);
  const byAct = new Map();
  for (const b of rows) {
    const act = b.act.value;
    if (byAct.has(act)) continue;
    byAct.set(act, { act, date: b.date?.value ?? null, title: b.title.value, file: b.file.value });
  }
  index = [...byAct.values()].sort((a, b) => String(b.date).localeCompare(String(a.date)));
  writeFileSync(INDEX, JSON.stringify(index, null, 1));
  console.log(`index: ${index.length} messages harvested`);
}

const strip = (html) => String(html)
  .replace(/<(script|style)[\s\S]*?<\/\1>/gi, ' ')
  .replace(/<[^>]+>/g, ' ')
  // one pass, so a decoded '&' is never decoded again (&amp;lt; stays &lt;)
  .replace(/&(nbsp|lt|gt|amp|quot|#\d+);/g, (_, e) => ({ nbsp: ' ', lt: '<', gt: '>', amp: '&', quot: '"' })[e] ?? String.fromCodePoint(+e.slice(1)))
  .replace(/\s+/g, ' ').trim();

let fetched = 0, cached = 0, failed = 0;
for (const m of index.slice(0, LIMIT)) {
  const id = m.file.split('/').pop().replace(/\.html?$/i, '');
  const out = `db/botschaften/${id}.txt`;
  if (existsSync(out)) { cached++; continue; }
  try {
    const html = execFileSync('curl', ['-sSL', '--max-time', '180', '-A', UA, m.file], { encoding: 'utf8', maxBuffer: 256e6 });
    writeFileSync(out, strip(html));
    fetched++;
    await sleep(200);
  } catch (e) {
    failed++;
    if (failed <= 5) console.error(`  ! ${id}: ${String(e.message).slice(0, 80)}`);
  }
  if ((fetched + cached) % 50 === 0) process.stdout.write(`\r  ${fetched + cached}/${Math.min(LIMIT, index.length)} · ${fetched} downloaded`);
}
process.stdout.write('\n');
console.log(`messages: ${fetched} downloaded, ${cached} cached, ${failed} failed (of ${Math.min(LIMIT, index.length)} requested)`);
