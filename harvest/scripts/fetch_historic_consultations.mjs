// Federal consultations 1960-1991, from the Federal Archives.
//
// Our Fedlex series starts in 1992, which is where the machine-readable record
// starts — not where the practice starts. The Federal Archives published a
// metadata database of every consultation from 1960 to 1991: title, lead
// department, opening and closing dates, addressees, and the Federal Gazette
// reference.
//
// Adding it roughly doubles the series and pushes it back past the events that
// shaped it: the 1970 guidelines on the pre-legislative procedure, and the
// Consultation Act of 2005 with its three-month minimum. A rule's effect is
// only visible against the practice that preceded it.
import { writeFileSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const URL = 'https://sfa-laboratory.ch/bar-ogd/bar-02/Metadatenbank-Vernehmlassungen-OGD-V1-3.csv';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
mkdirSync('db/historic', { recursive: true });
const file = 'db/historic/vernehmlassungen_1960_1991.csv';

execFileSync('curl', ['-sSL', '--max-time', '120', '-A', UA, '-o', file, URL], { stdio: ['ignore', 'pipe', 'pipe'] });
// The file is Latin-1, and reading it as UTF-8 turns every umlaut into a
// replacement character — including inside department names used as keys.
const text = execFileSync('iconv', ['-f', 'ISO-8859-1', '-t', 'UTF-8', file], { encoding: 'utf8', maxBuffer: 64e6 });

function parseCsv(t, sep = ';') {
  const rows = []; let field = '', row = [], q = false;
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (q) { if (c === '"') { if (t[i + 1] === '"') { field += '"'; i++; } else q = false; } else field += c; }
    else if (c === '"') q = true;
    else if (c === sep) { row.push(field); field = ''; }
    else if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; }
    else if (c !== '\r') field += c;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  return rows;
}
const rows = parseCsv(text);
// Header cells contain embedded newlines and explanatory parentheses, so they
// are matched on a distinctive fragment rather than compared whole.
const head = rows[0].map((h) => h.replace(/\s+/g, ' ').trim());
const col = (frag) => head.findIndex((h) => h.toLowerCase().includes(frag.toLowerCase()));
const iNr = col('Nr'), iType = col('Typ des Vernehmlassungs'), iTitle = col('Titel des Vernehmlassung');
const iDept = col('Federführendes Departement'), iAbbr = col('Abkürzung'), iOffice = col('Federführendes Amt');
const iYear = col('Jahr'), iStart = col('Beginn der Vernehmlassungsfrist'), iEnd = col('Ende der Vernehmlassungsfrist');
const iAddr = col('Adressaten'), iBBl = col('Fundort im BBl');

const date = (v) => {
  const s = String(v || '').trim();
  let m = /^(\d{1,2})\.(\d{1,2})\.(\d{4})$/.exec(s);
  if (m) return `${m[3]}-${String(m[2]).padStart(2, '0')}-${String(m[1]).padStart(2, '0')}`;
  m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  return m ? s : null;
};

const out = [];
for (const r of rows.slice(1)) {
  if (!r.some(Boolean)) continue;
  const title = (r[iTitle] || '').replace(/\s+/g, ' ').trim();
  if (!title) continue;
  const start = date(r[iStart]), end = date(r[iEnd]);
  out.push({
    id: (r[iNr] || '').trim() || null,
    title,
    type: (r[iType] || '').trim() || null,
    department: (r[iDept] || '').replace(/\s+/g, ' ').trim() || null,
    department_abbr: (r[iAbbr] || '').trim() || null,
    office: (r[iOffice] || '').replace(/\s+/g, ' ').trim() || null,
    year: Number((r[iYear] || '').trim()) || (start ? +start.slice(0, 4) : null),
    start, end,
    duration_days: start && end ? Math.round((new Date(end) - new Date(start)) / 86400000) : null,
    addressees: (r[iAddr] || '').replace(/\s+/g, ' ').trim() || null,
    bbl_reference: (r[iBBl] || '').replace(/\s+/g, ' ').trim() || null,
  });
}

const withDuration = out.filter((c) => c.duration_days !== null && c.duration_days >= 0 && c.duration_days < 1000);
const years = out.map((c) => c.year).filter(Boolean);
writeFileSync('public/data/historic_consultations.json', JSON.stringify({
  schema: 'evidence-layer/historic-consultations@1',
  generated_at: new Date().toISOString(),
  source: 'https://opendata.swiss — Schweizerisches Bundesarchiv, Metadatenbank Vernehmlassungen 1960–1991',
  file: URL,
  coverage: {
    consultations: out.length,
    years: years.length ? [Math.min(...years), Math.max(...years)] : null,
    with_both_dates: withDuration.length,
    without_usable_dates: out.length - withDuration.length,
  },
  caveats: [
    'A Federal Archives metadata database, not the Fedlex record: it carries no documents, no participant lists and no result reports, so only dates, titles and departments can be compared with the modern series.',
    'Dates are as recorded in the archive. Entries with no closing date, or an implausible span, are excluded from duration statistics and counted separately.',
    'The three-month minimum of the Consultation Act did not exist before 2005; for most of this period the reference was the 1970 guidelines on the pre-legislative procedure. Measuring these years against today\'s rule is a comparison with a standard that had not been written yet, and is only meaningful as a description of practice.',
  ],
  consultations: out,
}, null, 1));
console.log(`historic consultations: ${out.length} (${Math.min(...years)}–${Math.max(...years)}) · ${withDuration.length} with usable dates`);
const byDecade = {};
for (const c of withDuration) { const d = `${Math.floor(c.year / 10) * 10}s`; (byDecade[d] ??= []).push(c.duration_days); }
for (const [d, v] of Object.entries(byDecade).sort()) {
  const s = [...v].sort((a, b) => a - b);
  console.log(`  ${d}: ${String(v.length).padStart(4)} consultations · median ${s[s.length >> 1]} days · under 90 days: ${(100 * v.filter((x) => x < 90).length / v.length).toFixed(0)}%`);
}
