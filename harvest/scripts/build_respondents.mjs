// Who actually ANSWERS consultations — the association power map.
//
// The addressee list says who was invited; the Ergebnisbericht carries a
// "Verzeichnis der Eingaben" naming who actually submitted a position. That
// second list is the one that matters: an invitation is a legal entitlement,
// a submission is an act of influence. Nobody can currently answer "what has
// this association asked the state for, across twenty years?" — this is the
// first table of that answer.
//
// Structure: a category heading (cantons, parties, associations, ...) followed
// by rows of "ABBREVIATION    Full name / nom / nome".
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { applyRespondentPrivacy } from './lib/respondent_privacy.mjs';

const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const LIMIT = Number(process.argv.find((a) => a.startsWith('--limit='))?.split('=')[1] ?? 150);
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

const meta = new Map(cons.map((c) => [c.uri, c]));

const reports = docs
  .filter((d) => (!BOTH || hasBoth(d.consultation)) && d.kind === 'ergebnisbericht' && d.language === 'DEU' && d.format === 'pdf-a')
  .map((d) => ({ ...d, start: meta.get(d.consultation)?.start || '', title_de: meta.get(d.consultation)?.title_de || '' }))
  .sort((a, b) => String(b.start).localeCompare(String(a.start)))
  .slice(0, LIMIT);

// Ergebnisberichte use several headings for the same list. Surveying the
// cached corpus, "Eingegangene Stellungnahmen" is MORE common than
// "Verzeichnis der Eingaben" — matching only the latter missed 69% of reports.
const LIST_HEADING = /Verzeichnis der Eingaben|Liste der Eingaben|Eingegangene Stellungnahmen|Liste der (Vernehmlassungsteilnehmer|Teilnehmer)|Teilnehmerverzeichnis|Liste des organismes ayant r.pondu|Liste des participants|Elenco dei partecipanti/i;
const CATEGORY = [
  ['cantons', /^\s*Kantone\b|^\s*Cantons\b/i],
  ['parties', /Politische Parteien|Partis politiques/i],
  ['municipal', /Gemeinden|St.dte|Berggebiete|communes/i],
  ['economy', /Dachverb.nde der Wirtschaft|associations fa.ti.res de l.économie|Wirtschaftsverb.nde/i],
  ['other', /Weitere|Organisationen|Verb.nde|Interessierte Kreise|autres milieux/i],
];
// row: short code in the left column, name to its right
const segs = (line) => {
  const out = []; const re = /\S(?:.*?\S)?(?=\s{2,}|$)/g; let m;
  while ((m = re.exec(line)) !== null) if (m[0].trim()) out.push({ col: m.index, text: m[0].trim() });
  return out;
};
const germanPart = (s) => (s || '').split('/')[0].trim();

// An organisation name, not a fragment of prose. Report bodies contain plenty
// of short lines, so the filter has to be positive about what a name looks
// like rather than merely excluding known noise.
function isOrganisationName(name) {
  if (!name || name.length < 4 || name.length > 90) return false;
  if (/^\d/.test(name)) return false;
  if (!/^[A-ZÀ-ÝÄÖÜ]/.test(name)) return false;               // names start capitalised
  const words = name.split(/\s+/);
  if (words.length > 10) return false;                        // a sentence, not a name
  if (/[.!?]$/.test(name) && !/\b[A-ZÄÖÜ]{2,}\.$/.test(name)) return false;  // ends like prose
  if (/^(seite|page|inhalt|anhang|annexe|bericht|vernehmlassung|zusammenfassung|einleitung|ausgangslage|artikel|absatz|kapitel|ziffer|abbildung|tabelle)\b/i.test(name)) return false;
  // the section's own multilingual headings, and the marker used for bodies
  // that explicitly declined to comment — neither is an organisation
  if (/^(verzeichnis|liste d|elenco|eingegangene|teilnehmerverzeichnis|verzicht auf|renonce|rinuncia)/i.test(name)) return false;
  // prose markers: German function words that do not open an organisation name
  if (/^(der|die|das|dies|diese|dieser|den|dem|des|ein|eine|einer|und|oder|aber|dass|damit|weil|wenn|wird|werden|wurde|wurden|kann|können|soll|sollen|muss|müssen|ist|sind|war|waren|hat|haben|nicht|auch|noch|nur|bei|von|zur|zum|für|mit|nach|über|unter|durch|gegen|ohne|sowie|somit|daher|zudem|ferner|jedoch|innerhalb|ausserhalb|gemäss|betreffend|anlässlich)\b/i.test(name)) return false;
  // Four rules that separate a wrapped sentence from a long organisation name
  // without penalising length — Swiss bodies legitimately carry seven-word
  // trilingual names ("Sozialdemokratische Partei der Schweiz SPS Parti
  // socialiste suisse PSS"), so a word cap would delete real respondents while
  // leaving table rows and running prose in place.
  // The report describing itself. Matched as a PREFIX, not a whole word:
  // "Vernehmlassungsbericht: Änderung Zivilgesetzbuch" is the document's own
  // title and was being counted as a body that submitted a position.
  if (/\b(vernehmlassung|anh(ö|o)rung|ergebnisbericht|ergebnisse d)/i.test(name)) return false;
  if (/[:;]/.test(name)) return false;                         // a heading or a table label
  if (/\b(19|20)\d{2}\b/.test(name)) return false;             // a date belongs to prose
  if ((name.match(/,/g) || []).length >= 3) return false;      // a wrapped enumeration of cantons
  if (/\b(wird|werden|wurde|wurden|worden|genommen|verzichtet|bezogen|beauftragte|eingereicht|erfolgt|erfolgte|finden|sollen|sollte|müssen|können|haben|hatte|hatten|betrifft)\b/i.test(name)) return false;
  return true;
}

const perConsultation = [], counts = new Map();
let ok = 0, noList = 0, failed = 0;
for (const d of reports) {
  const id = d.url.split('/').pop().replace(/\.pdf$/, '');
  const pdf = `db/consultation-pdfs/${id}.pdf`;
  try {
    if (!existsSync(pdf)) {
      const r = await fetch(d.url, { headers: { 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(120000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      writeFileSync(pdf, Buffer.from(await r.arrayBuffer()));
      await sleep(400);
    }
    const lines = execFileSync('pdftotext', ['-layout', pdf, '-'], { encoding: 'utf8', maxBuffer: 96e6 }).split('\n');
    const start = lines.findIndex((l) => LIST_HEADING.test(l));
    if (start < 0) { noList++; continue; }

    // The list has no explicit end marker, so it must be bounded: without this
    // the single-column fallback runs on into the report's prose and invents
    // "respondents" like "werden." — one report yielded 2,074 of them.
    let cat = null;
    const found = [];
    let misses = 0;
    for (const line of lines.slice(start + 1)) {
      if (!line.trim()) continue;
      // The bound was raised back from 12 after tightening isOrganisationName:
      // the stricter name test already makes misses accumulate faster, and
      // combining both cost 49 consultations' lists to buy precision the name
      // test had already bought.
      if (misses >= 25) break;                       // list has clearly ended
      const hit = CATEGORY.find(([, re]) => re.test(line));
      if (hit) { cat = hit[0]; continue; }
      const s = segs(line);
      if (!s.length) continue;
      let abbreviation = null, raw = null;
      if (s.length >= 2 && s[0].col <= 12 && s[0].text.length <= 18 && s[1].col >= 8) {
        // "ABBR    Full name" layout
        abbreviation = s[0].text; raw = s[1].text;
      } else if (s.length === 1 && s[0].col <= 12 && s[0].text.length >= 4) {
        // plain one-name-per-line layout, used by some reports
        raw = s[0].text;
      } else continue;
      const name = germanPart(raw);
      if (!isOrganisationName(name)) { misses++; continue; }
      misses = 0;
      found.push({ category: cat, abbreviation, name });
    }
    if (!found.length) { noList++; continue; }

    const seen = new Set(), clean = [];
    for (const f of found) {
      const k = f.name.toLowerCase();
      if (seen.has(k)) continue;
      seen.add(k); clean.push(f);
      if (!counts.has(f.name)) counts.set(f.name, { name: f.name, categories: new Set(), consultations: 0 });
      counts.get(f.name).categories.add(f.category || 'unclassified');
      counts.get(f.name).consultations++;
    }
    perConsultation.push({
      consultation: d.consultation, start: d.start, title: d.title_de?.slice(0, 120),
      report_url: d.url, respondents: clean.length,
      names: clean.map((x) => ({ category: x.category, name: x.name, abbreviation: x.abbreviation })),
      by_category: clean.reduce((a, x) => (a[x.category || 'unclassified'] = (a[x.category || 'unclassified'] || 0) + 1, a), {}),
    });
    ok++;
  } catch { failed++; }
  process.stdout.write(`\r  reports parsed: ${ok} · no respondent list: ${noList} · failed: ${failed}`);
}
console.log();

const ranked = [...counts.values()]
  .map((o) => ({ organisation: o.name, categories: [...o.categories], consultations_responded: o.consultations }))
  .filter((o) => o.consultations_responded >= 2)
  .sort((a, b) => b.consultations_responded - a.consultations_responded);
const catTotals = {};
for (const p of perConsultation) for (const [c, n] of Object.entries(p.by_category)) catTotals[c] = (catTotals[c] || 0) + n;

const doc = {
  schema: 'evidence-layer/respondents@1',
  generated_at: new Date().toISOString(),
  question: 'Which organisations actually submit positions in federal consultations, and how often?',
  why_it_matters: 'An invitation is a legal entitlement; a submission is an act of influence. This is the first table of the question nobody can currently answer — what a given association has asked the state for, and how consistently.',
  reproducibility: 'Recomputable from public/data/consultation_documents.json; each row links the Ergebnisbericht it was read from.',
  coverage: { reports_examined: reports.length, parsed: ok, no_respondent_list_found: noList, failed, distinct_respondents: counts.size },
  respondents_by_category: catTotals,
  caveats: [
    'Ergebnisberichte are not uniform: some carry no "Verzeichnis der Eingaben" at all, and those are counted separately rather than silently dropped.',
    'The extractor requires a short code in the left column beside a name; respondents listed in prose or in a different layout are missed.',
    'Only the German-language part of a multilingual name is kept, so bodies listed French-first may be recorded under the other form.',
    'Responding is not influence: many submissions are brief, and cantons and parties respond by entitlement.',
    'A sample of the most recent reports, not the full archive.',
  ],
  most_frequent_respondents: ranked.slice(0, 60),
  per_consultation: perConsultation,
};
applyRespondentPrivacy(doc);
writeFileSync('public/data/respondents.json', JSON.stringify(doc, null, 1));
console.log(`parsed ${ok} reports · distinct respondents ${counts.size}`);
console.log('respondents by category:', JSON.stringify(catTotals));
console.log('most frequent respondents:');
for (const r of ranked.slice(0, 15)) console.log(`  ${String(r.consultations_responded).padStart(4)}  ${r.organisation.slice(0, 60)}`);
