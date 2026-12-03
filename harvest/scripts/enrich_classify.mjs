// Enrich the bill→sector overrides cache (scripts/data/sector_overrides.json)
// for titles the keyword heuristic can't classify. Key-optional: without
// ANTHROPIC_API_KEY it only reports coverage and exits 0 — the ETL then falls
// back to the heuristic plus whatever the cache already holds.
//
// Existing cache entries are treated as reviewed and are NEVER overwritten
// (an explicit null is a reviewed "outside taxonomy" verdict, not a gap).
// Run after a data refresh:  node scripts/enrich_classify.mjs
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { classifyBill } from './lib/metrics.mjs';

const CACHE_PATH = 'scripts/data/sector_overrides.json';
const TAXONOMY = ['Gesundheit', 'Soziale Sicherheit', 'Umwelt', 'Energie', 'Verkehr',
  'Landwirtschaft', 'Sicherheit', 'Aussenpolitik', 'Bildung', 'Kultur', 'Kommunikation', 'Wirtschaft'];

const votes = JSON.parse(readFileSync('public/data/parliamentary_votes.json', 'utf8'));
const cache = existsSync(CACHE_PATH)
  ? JSON.parse(readFileSync(CACHE_PATH, 'utf8'))
  : { _meta: { taxonomy: TAXONOMY }, sectors: {} };

const titles = [...new Set(votes.map((v) => String(v.title_de ?? '').trim()).filter(Boolean))];
const pending = titles.filter((t) => !classifyBill(t) && !Object.prototype.hasOwnProperty.call(cache.sectors, t));

console.log(`${titles.length} distinct titles | heuristic covers ${titles.filter((t) => classifyBill(t)).length} | cached ${Object.keys(cache.sectors).length} | pending ${pending.length}`);
if (pending.length === 0) { console.log('Nothing to classify.'); process.exit(0); }
if (!process.env.ANTHROPIC_API_KEY) {
  console.log(`No ANTHROPIC_API_KEY — skipping model classification. ${pending.length} titles stay unclassified (excluded from sector analyses).`);
  process.exit(0);
}

let Anthropic;
try { ({ default: Anthropic } = await import('@anthropic-ai/sdk')); }
catch { console.error('ANTHROPIC_API_KEY is set but @anthropic-ai/sdk is not installed. Run: npm i -D @anthropic-ai/sdk'); process.exit(1); }
const client = new Anthropic();

const SCHEMA = {
  type: 'object',
  properties: {
    classifications: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          index: { type: 'integer', description: 'Index of the title in the given list' },
          sector: { anyOf: [{ type: 'string', enum: TAXONOMY }, { type: 'null' }], description: 'Policy sector, or null if procedural/institutional/justice (outside the lobby-sector taxonomy)' },
        },
        required: ['index', 'sector'],
        additionalProperties: false,
      },
    },
  },
  required: ['classifications'],
  additionalProperties: false,
};

const SYSTEM = `Du klassifizierst Titel von Geschäften des Schweizer Parlaments in Politiksektoren.
Erlaubte Sektoren: ${TAXONOMY.join(', ')}.
Gib null zurück für rein prozedurale, institutionelle oder justizielle Geschäfte (Ordnungsanträge, Budgets, Staatsorganisation, Straf-/Zivilrecht ohne Sektorbezug).
Konventionen dieses Datensatzes: Migration/Asyl/Einbürgerung → Sicherheit; Wohnen/Mietrecht/Arbeitsrecht → Wirtschaft; Medien/Sprache → Kultur; Digitales/Post/Telekom → Kommunikation.`;

async function classifyChunk(chunk) {
  const list = chunk.map((t, i) => `${i}: ${t}`).join('\n');
  for (let attempt = 0; attempt < 2; attempt++) {
    const msg = await client.messages.create({
      model: 'claude-opus-4-8',
      max_tokens: 16000,
      thinking: { type: 'adaptive' },
      system: SYSTEM,
      output_config: { format: { type: 'json_schema', schema: SCHEMA } },
      messages: [{ role: 'user', content: `Klassifiziere jeden Titel:\n${list}` }],
    });
    const text = msg.content.find((b) => b.type === 'text')?.text ?? '';
    try {
      const out = JSON.parse(text).classifications;
      const valid = out.every((c) => Number.isInteger(c.index) && c.index >= 0 && c.index < chunk.length
        && (c.sector === null || TAXONOMY.includes(c.sector)));
      if (valid && out.length === chunk.length) return out;
      console.warn(`Attempt ${attempt + 1}: invalid/incomplete result (${out.length}/${chunk.length}), retrying`);
    } catch (e) {
      console.warn(`Attempt ${attempt + 1}: parse failure, retrying — ${e.message}`);
    }
  }
  return null; // give up on this chunk; titles remain unclassified (honest fallback)
}

const CHUNK = 40;
let added = 0;
for (let i = 0; i < pending.length; i += CHUNK) {
  const chunk = pending.slice(i, i + CHUNK);
  const result = await classifyChunk(chunk);
  if (!result) { console.warn(`Chunk ${i / CHUNK}: skipped after retries`); continue; }
  for (const c of result) { cache.sectors[chunk[c.index]] = c.sector; added++; }
  console.log(`Chunk ${i / CHUNK + 1}: ${result.length} classified`);
}

if (added > 0) {
  cache._meta = { ...cache._meta, last_enriched: new Date().toISOString().slice(0, 10), enriched_by: 'claude-opus-4-8 via enrich_classify.mjs' };
  writeFileSync(CACHE_PATH, JSON.stringify(cache, null, 2) + '\n');
  console.log(`Wrote ${added} new classifications to ${CACHE_PATH}. Spot-check new entries before relying on them.`);
}
