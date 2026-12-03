// Federal subsidies, aggregate only: what the Confederation transfers to third parties.
//
// There is no official federal open dataset that names the recipients of federal
// subsidies (see docs/measures/subsidies.md for what was checked). What the Federal
// Finance Administration (EFV) does publish as machine-readable open data is the
// whole federal budget by type of expenditure and by task area, 1990-2030, on
// opendata.swiss ("Bundesfinanzen - Gesamthaushalt"). This script keeps the rows
// that bear on subsidies and writes them with provenance. No recipient is read,
// stored or inferred, so no natural person or sole proprietorship can appear.
//
// The download link on the EFV page carries a content hash that changes with every
// release, so the script resolves it from the landing page instead of hard-coding it.
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';

const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const LANDING = 'https://www.efv.admin.ch/efv/de/home/finanzberichterstattung/daten/open_gov_data1.html';
const CACHE = process.env.SUBSIDIES_CACHE || 'db/subsidies';
const OUT = process.env.SUBSIDIES_OUT || 'public/data/subsidies.json';
mkdirSync(CACHE, { recursive: true });

const curl = (args) => execFileSync('curl', ['-sSL', '--max-time', '180', '-A', UA, ...args], { maxBuffer: 128e6 });
const sha256 = (buf) => createHash('sha256').update(buf).digest('hex');

// RFC 4180 enough for this file: quoted fields, doubled quotes, \n or \r\n rows.
export function parseCsv(text) {
  const rows = [];
  let row = [], field = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else q = false; } else field += c;
    } else if (c === '"') q = true;
    else if (c === ',') { row.push(field); field = ''; }
    else if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; }
    else if (c !== '\r') field += c;
  }
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  return rows;
}

// Stage of a year in the file. The file mixes accounts, budget and financial plan without
// a flag; the page states "Rechnung" is published each March and "Voranschlag" each August.
// Only years up to the last full accounts year before the file date are called "actual".
export function stageOf(year, lastActual) {
  if (year <= lastActual) return 'actual';
  if (year === lastActual + 1) return 'not_flagged';
  return 'budget_or_plan';
}

function main() {
  const landing = curl([LANDING]).toString('utf8');
  const m = /href="(https:\/\/www\.efv\.admin\.ch\/dam\/de\/sd-web\/[^"]+\/bundeshaushalt_de\.csv)"/.exec(landing);
  if (!m) throw new Error('bundeshaushalt_de.csv link not found on the EFV page');
  const url = m[1];
  const file = `${CACHE}/bundeshaushalt_de.csv`;
  if (!existsSync(file)) curl(['-o', file, url]);
  const raw = readFileSync(file);
  const retrieved_at = new Date().toISOString();
  const published = (/Gesamthaushalt\s*CSV[^<]*?(\d{1,2}\.\s*\w+\s*\d{4})/s.exec(landing.replace(/<[^>]*>/g, ' ')) || [])[1] || null;

  const rows = parseCsv(raw.toString('utf8'));
  const head = rows[0];
  const ix = Object.fromEntries(head.map((h, i) => [h, i]));
  const recs = rows.slice(1).filter((r) => r.length === head.length).map((r) => ({
    topic: r[ix.topic], year: +r[ix.year], value: r[ix.value] === '' ? null : Number(r[ix.value]),
    level: +r[ix.category_level], path: r[ix.path].replace(/ \(CHF\)$/, ''), unit: r[ix.unit],
  }));
  // Last year that is certainly an accounts year: the ones before the budget year in the file.
  const publishedYear = published ? +published.slice(-4) : new Date().getFullYear();
  const lastActual = publishedYear - 2; // accounts of year N-1 appear in March N; budget N+1 in August N
  const pick = (topic, maxLevel, prefix = '') => recs
    .filter((r) => r.topic === topic && r.level <= maxLevel && r.value !== null && r.year >= 1990 && r.path.startsWith(prefix))
    .map((r) => ({ year: r.year, stage: stageOf(r.year, lastActual), level: r.level, path: r.path, chf: Math.round(r.value) }));

  const byType = pick('Ausgaben nach Art', 4);
  // Cash-flow statement up to 2022 (old accounting model): the only series that reaches back before 2023.
  const byTypeOld = pick('Finanzierungsrechnung (bis 2022)', 3, 'Ordentliche Ausgaben')
    .concat(pick('Finanzierungsrechnung (bis 2022)', 1, 'Ausserordentliche Ausgaben'));
  const byTask = pick('Ausgaben nach Aufgabengebiet', 3);
  const doc = {
    schema: 'evidence-layer/subsidies@1',
    generated_at: retrieved_at,
    legal_basis: 'Subventionsgesetz (SuG, SR 616.1): Finanzhilfen und Abgeltungen; Finanzhaushaltgesetz (FHG, SR 611.0): Staatsrechnung and Voranschlag are published by the EFV.',
    granularity: 'aggregate: federal expenditure by type (Art) and by task area (Aufgabengebiet); no recipient, no credit level',
    recipient_level: {
      available: false,
      note: 'No official federal open dataset names subsidy recipients. Payments to natural persons or sole proprietorships (e.g. farm direct payments) are never ingested at recipient level.',
    },
    provenance: [{
      source_id: 'efv_subsidies',
      url,
      landing_page: LANDING,
      retrieved_at,
      sha256: sha256(raw),
      bytes: raw.length,
      published_on_page: published,
      license: 'opendata.swiss: open use, attribution required (terms_open)',
      dataset: 'https://opendata.swiss/de/dataset/bundesfinanzen-gesamthaushalt',
    }],
    coverage: {
      rows_in_file: recs.length,
      years: [Math.min(...byTypeOld.map((r) => r.year)), Math.max(...byType.map((r) => r.year))],
      last_year_treated_as_actual: lastActual,
      rows_by_type: byType.length,
      rows_by_type_until_2022: byTypeOld.length,
      rows_by_task_area: byTask.length,
    },
    expenditure_by_type: byType,
    expenditure_by_type_until_2022: byTypeOld,
    expenditure_by_task_area: byTask,
  };
  writeFileSync(OUT, JSON.stringify(doc, null, 1));
  console.log(`subsidies: ${byType.length} type rows, ${byTask.length} task rows, sha256 ${doc.provenance[0].sha256.slice(0, 12)}, last actual ${lastActual}`);
}

if (process.argv[1] && import.meta.url === new URL(process.argv[1], 'file://').href) main();
