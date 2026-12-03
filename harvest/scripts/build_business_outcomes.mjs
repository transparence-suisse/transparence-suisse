// Legislative mortality: how parliamentary business ends.
//
// Killing a proposal is the most effective and least visible outcome anyone can
// obtain — far quieter than defeating it in a recorded vote. Motions lapse,
// postulates are written off, initiatives are shelved. Curia Vista records all
// of it and nobody profiles it.
//
// Access note: the Business entity holds very large text fields, and deep
// $skip paging over it fails outright. It does accept filters on BusinessType
// and BusinessStatus, so the distribution is obtained by COUNTING each
// (type, status) cell with $inlinecount rather than downloading the corpus.
import { writeFileSync } from 'node:fs';

const ODATA = 'https://ws.parlament.ch/odata.svc';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function probe(filter) {
  const url = `${ODATA}/Business?$filter=${encodeURIComponent(filter)}&$inlinecount=allpages&$top=1&$format=json`;
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(90000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const d = (await r.json()).d;
      const rows = Array.isArray(d) ? d : d.results;
      return { count: Number(d.__count ?? rows.length), sample: rows[0] || null };
    } catch { await sleep(2000 * (attempt + 1)); }
  }
  return null;
}

// Discover the vocabularies by SAMPLING rather than guessing codes: status
// values live in the 200s and type values in the low tens, so blind
// enumeration over 1..40 found nothing at all and cost a timeout to learn.
async function sample(filter, top = 300) {
  const url = `${ODATA}/Business?$filter=${encodeURIComponent(filter)}&$top=${top}&$format=json`;
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(90000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const d = (await r.json()).d;
      return Array.isArray(d) ? d : d.results;
    } catch { await sleep(2000 * (attempt + 1)); }
  }
  return [];
}

const statusMap = new Map(), typeMap = new Map();
for (let t = 1; t <= 14; t++) {
  const rows = await sample(`Language eq 'DE' and BusinessType eq ${t}`);
  for (const x of rows) {
    if (x.BusinessStatus != null) statusMap.set(x.BusinessStatus, x.BusinessStatusText || null);
    if (x.BusinessType != null) typeMap.set(x.BusinessType, x.BusinessTypeName || null);
  }
  process.stdout.write(`\r  sampling type ${t}/14 · statuses seen ${statusMap.size}`);
  await sleep(200);
}
console.log();

const statuses = [], types = [];
for (const [code, text] of statusMap) {
  const p = await probe(`Language eq 'DE' and BusinessStatus eq ${code}`);
  if (p && p.count > 0) statuses.push({ code, text, businesses: p.count });
  await sleep(150);
}
for (const [code, name] of typeMap) {
  const p = await probe(`Language eq 'DE' and BusinessType eq ${code}`);
  if (p && p.count > 0) types.push({ code, name, businesses: p.count });
  await sleep(150);
}
console.log(`  vocabularies: ${statuses.length} statuses · ${types.length} types`);

// cross-tabulate the instrument types that individual members control
const MEMBER_INSTRUMENTS = types.filter((t) => /motion|postulat|interpellation|anfrage|initiative/i.test(t.name || ''));
const cross = [];
for (const t of MEMBER_INSTRUMENTS) {
  for (const s of statuses) {
    const p = await probe(`Language eq 'DE' and BusinessType eq ${t.code} and BusinessStatus eq ${s.code}`);
    if (p && p.count > 0) cross.push({ type: t.name, status: s.text, businesses: p.count });
    await sleep(120);
  }
  process.stdout.write(`\r  cross-tabulating: ${t.name}`.padEnd(60));
}
console.log();

const byType = {};
for (const c of cross) {
  (byType[c.type] ??= { type: c.type, total: 0, outcomes: [] });
  byType[c.type].total += c.businesses;
  byType[c.type].outcomes.push({ status: c.status, businesses: c.businesses });
}
for (const t of Object.values(byType)) {
  t.outcomes.sort((a, b) => b.businesses - a.businesses);
  for (const o of t.outcomes) o.share_pct = +(100 * o.businesses / t.total).toFixed(1);
}

const doc = {
  schema: 'evidence-layer/business-outcomes@1',
  generated_at: new Date().toISOString(),
  question: 'How does parliamentary business actually end — and how much of it dies quietly rather than in a recorded decision?',
  result: 'NEGATIVE — the question cannot be answered from this field. BusinessStatus is effectively CONSTANT: across ~67,000 businesses only two codes occur and both are labelled "Erledigt" (completed), covering 62,960 of them. Whether a motion was adopted, rejected, withdrawn or written off is simply not carried there; it lives in free-text fields such as Proceedings, or in the resolution records. The instrument-type counts below are sound and useful as reference (15,855 interpellations, 11,838 motions, 5,496 postulates, 2,861 parliamentary initiatives), but the mortality profile this script was written to produce is not obtainable this way. Recorded so the attempt is not repeated.',
  method: 'Counts obtained by probing each (BusinessType, BusinessStatus) cell with $inlinecount. The Business entity rejects deep $skip paging, so the corpus is never downloaded.',
  reproducibility: 'Recomputable from the parlament.ch OData Business entity; every cell is one countable query.',
  coverage: { status_codes_found: statuses.length, type_codes_found: types.length, cross_cells: cross.length },
  caveats: [
    'Status vocabulary is the parliament\'s own; "Erledigt" (completed) covers several distinct endings and is not by itself informative about how a proposal fared.',
    'Counts are current-state: a business shows its latest status, not its full path.',
    'No inference about WHY anything ended is made or possible from this data.',
  ],
  status_vocabulary: statuses.sort((a, b) => b.businesses - a.businesses),
  type_vocabulary: types.sort((a, b) => b.businesses - a.businesses),
  outcomes_by_instrument: Object.values(byType).sort((a, b) => b.total - a.total),
};
writeFileSync('public/data/business_outcomes.json', JSON.stringify(doc, null, 1));
console.log(`status codes: ${statuses.length} · type codes: ${types.length} · cross cells: ${cross.length}`);
console.log('status vocabulary (top):');
for (const s of doc.status_vocabulary.slice(0, 10)) console.log(`  ${String(s.businesses).padStart(6)}  ${s.text}`);
console.log('outcomes by member instrument:');
for (const t of doc.outcomes_by_instrument.slice(0, 5)) {
  console.log(`  ${t.type} (n=${t.total})`);
  for (const o of t.outcomes.slice(0, 4)) console.log(`      ${String(o.share_pct).padStart(5)}%  ${o.status}`);
}
