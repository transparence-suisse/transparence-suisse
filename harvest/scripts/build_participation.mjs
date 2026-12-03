// Who is invited into the pre-parliamentary phase — and in which legal capacity.
//
// Every consultation publishes an Adressatenliste. Its structure is fixed by
// VlG Art. 4 Abs. 3, which sorts addressees into statutory categories:
//   1 cantons · 2 parties in the Federal Assembly · 3 municipal/city/mountain
//   umbrella bodies · 4 NATIONAL ECONOMIC UMBRELLA BODIES · 5 other interested
//   circles
// Categories 1-4 are largely fixed by law and identical across consultations.
// Category 5 is where the department chooses WHO ELSE gets a seat — so it is
// the discretionary invitation list, and the closest thing Switzerland has to a
// record of who the state considers a stakeholder.
//
// This is a structural measure. It names organisations, not people, and asks
// who is in the room rather than what anyone did there.
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { scrubContact } from './lib/scrub.mjs';

const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const LIMIT = Number(process.argv.find((a) => a.startsWith('--limit='))?.split('=')[1] ?? 250);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
mkdirSync('db/consultation-pdfs', { recursive: true });

const docs = JSON.parse(readFileSync('public/data/consultation_documents.json', 'utf8')).documents;
const cons = JSON.parse(readFileSync('public/data/consultations.json', 'utf8'));

// --both: restrict to consultations that publish BOTH an addressee list and an
// Ergebnisbericht, so the invited set and the responding set describe the same
// consultations. Without it the two extractors sample independently and the
// comparison rests on whatever handful happens to overlap (it was 11 of 506).
const BOTH = process.argv.includes('--both');
const kindsByConsultation = new Map();
for (const d of docs) {
  if (d.language !== 'DEU' || d.format !== 'pdf-a') continue;
  if (!kindsByConsultation.has(d.consultation)) kindsByConsultation.set(d.consultation, new Set());
  kindsByConsultation.get(d.consultation).add(d.kind);
}
const hasBoth = (uri) => {
  const k = kindsByConsultation.get(uri);
  return !!k && k.has('participants') && k.has('ergebnisbericht');
};

const startOf = new Map(cons.map((c) => [c.uri, c.start]));

// newest first — recent invitation practice is what matters
const lists = docs
  .filter((d) => (!BOTH || hasBoth(d.consultation)) && d.kind === 'participants' && d.language === 'DEU' && d.format === 'pdf-a' && /^Adressatenliste/i.test(d.title))
  .map((d) => ({ ...d, start: startOf.get(d.consultation) || '' }))
  .sort((a, b) => String(b.start).localeCompare(String(a.start)))
  .slice(0, LIMIT);

// Two templates are in circulation: "1.     Kantone" and "1   Kantone". An
// earlier version required the period and silently parsed ZERO organisations
// out of 60% of the lists, which would have made every aggregate below a
// statement about the other 40% only.
const SECTION = [
  [1, /^\s*1[.)]?\s+Kantone/i],
  [2, /^\s*2[.)]?\s+In der Bundesversammlung vertretene/i],
  [3, /^\s*3[.)]?\s+Gesamtschweizerische Dachverb.nde der Gemeinden/i],
  [4, /^\s*4[.)]?\s+Gesamtschweizerische Dachverb.nde der Wirtschaft/i],
  [5, /^\s*5[.)]?\s+Weitere interessierte Kreise/i],
];
const CATEGORY = {
  1: 'cantons', 2: 'parties', 3: 'municipal umbrella bodies',
  4: 'national economic umbrella bodies', 5: 'other interested circles (discretionary)',
};
// left column only: the right-hand column is the postal address
const leftColumn = (line) => {
  const m = [...line.matchAll(/\S(?:.*?\S)?(?=\s{2,}|$)/g)].filter((x) => x.index < 50);
  return m.map((x) => x[0].trim()).join(' ').trim();
};
const NOISE = /^(\d{1,3}|seite|page|art\.|bitte|remarques|wichtige hinweise|osservazioni|nota bene|[-–•]|liste der|liste des|elenco)/i;

const perConsultation = [], orgCounts = new Map();
let fetched = 0, failed = 0;
for (const d of lists) {
  const id = d.url.split('/').pop().replace(/\.pdf$/, '');
  const pdf = `db/consultation-pdfs/${id}.pdf`;
  try {
    if (!existsSync(pdf)) {
      const r = await fetch(d.url, { headers: { 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(90000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      writeFileSync(pdf, Buffer.from(await r.arrayBuffer()));
      await sleep(400);                       // politeness between file fetches
    }
    const text = execFileSync('pdftotext', ['-layout', pdf, '-'], { encoding: 'utf8', maxBuffer: 64e6 });
    const lines = text.split('\n');
    let cat = null;
    const orgs = [];
    let block = [];
    const flush = () => {
      if (cat && block.length) {
        // contact e-mails/phones sit next to names in the PDF layout; never keep them
        const name = scrubContact(block[0]);
        if (name && name.length >= 4 && !NOISE.test(name)) orgs.push({ category: cat, name });
      }
      block = [];
    };
    for (const line of lines) {
      const hit = SECTION.find(([, re]) => re.test(line));
      if (hit) { flush(); cat = hit[0]; continue; }
      const l = leftColumn(line);
      if (!l) { flush(); continue; }
      block.push(l);
    }
    flush();
    // dedupe within a consultation
    const seen = new Set(), clean = [];
    for (const o of orgs) {
      const k = `${o.category}|${o.name.toLowerCase()}`;
      if (seen.has(k)) continue;
      seen.add(k); clean.push(o);
      const ck = `${o.name}`;
      if (!orgCounts.has(ck)) orgCounts.set(ck, { name: o.name, categories: new Set(), consultations: 0 });
      orgCounts.get(ck).categories.add(o.category);
      orgCounts.get(ck).consultations++;
    }
    perConsultation.push({
      consultation: d.consultation, start: d.start, url: d.url,
      organisations: clean.length,
      by_category: clean.reduce((a, o) => (a[o.category] = (a[o.category] || 0) + 1, a), {}),
      // names are kept so the invited set can be matched to the responding set
      // per BODY rather than per statutory category — category labels differ
      // between the two documents and cannot be aligned reliably
      names: clean.map((o) => ({ category: o.category, name: o.name })),
    });
    fetched++;
  } catch (e) {
    failed++;
  }
  process.stdout.write(`\r  addressee lists parsed: ${fetched} · failed: ${failed}`);
}
console.log();

const ranked = [...orgCounts.values()]
  .map((o) => ({ organisation: o.name, categories: [...o.categories].map((c) => CATEGORY[c]), consultations_invited: o.consultations }))
  .filter((o) => o.consultations_invited >= 2)
  .sort((a, b) => b.consultations_invited - a.consultations_invited);

const catTotals = {};
for (const p of perConsultation) for (const [c, n] of Object.entries(p.by_category)) catTotals[CATEGORY[c]] = (catTotals[CATEGORY[c]] || 0) + n;

const doc = {
  schema: 'evidence-layer/participation@1',
  generated_at: new Date().toISOString(),
  question: 'Who does the state invite into the phase where policy is actually settled, and in which statutory capacity?',
  legal_frame: 'VlG Art. 4 Abs. 3 fixes the addressee categories. Categories 1-4 are largely determined by law; category 5 ("weitere interessierte Kreise") is the department\'s discretionary choice.',
  reproducibility: 'Recomputable from public/data/consultation_documents.json — each row links the exact Adressatenliste PDF it was read from.',
  coverage: { addressee_lists_parsed: fetched, failed, consultations: perConsultation.length, distinct_organisations: orgCounts.size },
  invitations_by_statutory_category: catTotals,
  caveats: [
    'Extraction reads the left-hand column of a two-column PDF layout; organisation names running unusually wide can be truncated or merged.',
    'Multilingual variants of the same body appear on consecutive lines; only the first (German) line is taken as the canonical name, so French- or Italian-first entries may be recorded under the other name.',
    'This is the INVITATION list, not the list of who actually responded — being invited is not participating.',
    'A sample of the most recent lists, not the full archive; counts describe the sample.',
    'The statutory category "national economic umbrella bodies" covers BOTH sides of the labour market — employer federations (economiesuisse, Arbeitgeberverband, Gewerbeverband) and trade unions (SGB, Travail.Suisse, Kaufmännischer Verband). It must not be read as a count of business lobbying.',
    'Being invited in a statutory capacity is a legal entitlement, not evidence of influence; the interesting variation is category 5, which the department chooses.',
  ],
  most_invited_organisations: ranked.slice(0, 60),
  per_consultation: perConsultation,
};
writeFileSync('public/data/participation.json', JSON.stringify(doc, null, 1));
console.log(`consultations parsed: ${perConsultation.length} · distinct organisations: ${orgCounts.size}`);
console.log('invitations by statutory category:');
for (const [k, n] of Object.entries(catTotals).sort((a, b) => b[1] - a[1])) console.log(`  ${k.padEnd(42)} ${n}`);
console.log('most-invited organisations:');
for (const o of ranked.slice(0, 12)) console.log(`  ${String(o.consultations_invited).padStart(4)}  ${o.organisation.slice(0, 58)}`);
