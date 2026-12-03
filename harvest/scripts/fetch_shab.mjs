// Harvest commercial-register publications (SHAB/FOSC) into the local cache.
//
// This is the ECONOMIC half of the mission. The political registers describe
// who declares what; the commercial register records what actually happened to
// a company's board, daily, with names. Where a member of parliament appears in
// a board change, that is a fact about their economic role — which may or may
// not correspond to what the interest register says.
//
// IMPORTANT ON SCOPE: systematic detection of UNDECLARED mandates is Lobbywatch's
// established competence (~200 found per year, journalistically verified with a
// right-of-reply process we cannot match). This harvester is deliberately built
// as reusable infrastructure to hand them, not as a competing product. What we
// publish from it is the aggregate picture, not accusations of non-disclosure.
import { writeFileSync, mkdirSync } from 'node:fs';

const API = 'https://www.shab.ch/api/v1/publications';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const DAYS = Number(process.argv.find((a) => a.startsWith('--days='))?.split('=')[1] ?? 30);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const from = new Date(Date.now() - DAYS * 86400000).toISOString().slice(0, 10);
const pubs = [];
for (let page = 0; page < 40; page++) {
  const url = `${API}?publicationStates=PUBLISHED&rubrics=HR&publicationDate.start=${from}`
    + `&pageRequest.size=100&pageRequest.page=${page}`;
  const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(60000) });
  if (!r.ok) throw new Error(`SHAB HTTP ${r.status}`);
  const j = await r.json();
  const rows = j.content ?? [];
  pubs.push(...rows);
  process.stdout.write(`\r  HR publications since ${from}: ${pubs.length}`);
  if (rows.length < 100) break;
  await sleep(250);
}
console.log();

// keep only what we need; the register's own text lives in the per-publication XML
const items = pubs.map((p) => ({
  id: p.meta?.id,
  publication_number: p.meta?.publicationNumber,
  date: (p.meta?.publicationDate || '').slice(0, 10),
  sub_rubric: p.meta?.subRubric,
  canton: p.meta?.cantons?.[0] ?? null,
  title: p.meta?.title?.de || p.meta?.title?.fr || p.meta?.title?.it || null,
  uid: p.meta?.companyUid ?? null,
  xml: `${API}/${p.meta?.id}/xml`,
}));

mkdirSync('db/shab-snapshots', { recursive: true });
const day = new Date().toISOString().slice(0, 10);
writeFileSync(`db/shab-snapshots/shab_HR_${day}.json`, JSON.stringify(items, null, 1));

// Publications are written to the local cache (db/, gitignored) only. Titles of
// sole proprietorships can carry a natural person's name, and we never match
// members to register entries by surname (rule 1). No public/data output.
const doc = {
  schema: 'evidence-layer/shab@2',
  generated_at: new Date().toISOString(),
  window_days: DAYS,
  source: 'https://www.shab.ch/api/v1/publications (rubric HR — Handelsregister)',
  counts: { publications: items.length },
  publications: items,
};
writeFileSync(`db/shab-snapshots/shab_recent_${day}.json`, JSON.stringify(doc, null, 1));
console.log(`HR publications: ${items.length} (local cache only; nothing written to public/data)`);
