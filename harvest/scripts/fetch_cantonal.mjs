// The cantonal layer.
//
// Everything else in this project is federal. That is where the data is, and
// it is the wrong place to stop: Transparency International Switzerland calls
// cantons and their conferences "the most effective lobbyists in Bern", and
// cantonal politics — where most Swiss politics actually happens — is outside
// federal transparency rules entirely. No cantonal campaign finance is
// disclosed, no cantonal lobby register exists.
//
// What three cantons DO publish, as open data, is their own register of
// members' interest ties. Basel-Stadt, Basel-Landschaft and Bern each expose a
// CSV. They are the only cantonal equivalent of the federal register that can
// be read by machine, and nobody reads them together.
import { writeFileSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
mkdirSync('db/cantonal', { recursive: true });

const SOURCES = [
  {
    canton: 'BS', parliament: 'Grosser Rat Basel-Stadt', sep: ';',
    url: 'https://data.bs.ch/api/v2/catalog/datasets/100309/exports/csv?use_labels=true',
    page: 'https://data.bs.ch/explore/dataset/100309/',
    map: (r) => ({ member: `${r['Vorname Ratsmiglied'] || ''} ${r['Name Ratsmitglied'] || ''}`.trim(), party: r['Partei abgekürzt'] || null, interest: r['Interessensbindung'] || null, role: r['Funktion Ratsmitglied'] || null, category: r['Rubrik'] || null, start: null, end: null }),
  },
  {
    canton: 'BL', parliament: 'Landrat Basel-Landschaft', sep: ';',
    url: 'https://data.bl.ch/api/v2/catalog/datasets/13100/exports/csv?use_labels=true',
    page: 'https://data.bl.ch/explore/dataset/13100/',
    map: (r) => ({ member: `${r.person_vorname || ''} ${r.person_name || ''}`.trim(), party: null, interest: r.bindung_name || null, role: null, category: r.bindung_art || null, start: r.bindung_start || null, end: r.bindung_ende || null }),
  },
  {
    canton: 'BE', parliament: 'Grosser Rat Bern', sep: ',',
    url: 'https://ogd.parl.apps.be.ch/data/interessenbindung.csv',
    page: 'https://www.gr.be.ch',
    map: (r) => ({ member: `${r.interessenbindung_mitglied_vorname || ''} ${r.interessenbindung_mitglied_name || ''}`.trim(), party: r.interessenbindung_mitglied_partei || null, interest: r.interessenbindung_name || null, role: r.interessenbindung_funktion_deu || null, category: r.interessenbindung_typ || null, start: null, end: null }),
  },
];

// A CSV parser that respects quoted fields — Basel-Landschaft embeds semicolons
// inside quoted job descriptions, and splitting on the separator alone tore
// them into fragments.
function parseCsv(text, sep) {
  const rows = [];
  let field = '', row = [], inQuotes = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (inQuotes) {
      if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else inQuotes = false; }
      else field += c;
    } else if (c === '"') inQuotes = true;
    else if (c === sep) { row.push(field); field = ''; }
    else if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; }
    else if (c !== '\r') field += c;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  if (!rows.length) return [];
  const head = rows[0].map((h) => h.trim());
  return rows.slice(1).filter((r) => r.length >= head.length - 1 && r.some(Boolean))
    .map((r) => Object.fromEntries(head.map((h, i) => [h, (r[i] ?? '').trim()])));
}

const all = [];
const per = [];
for (const s of SOURCES) {
  try {
    const file = `db/cantonal/${s.canton}_interessenbindungen.csv`;
    execFileSync('curl', ['-sSL', '--max-time', '120', '-A', UA, '-o', file, s.url], { stdio: ['ignore', 'pipe', 'pipe'] });
    const text = execFileSync('cat', [file], { encoding: 'utf8', maxBuffer: 64e6 });
    const rows = parseCsv(text, s.sep).map(s.map).filter((r) => r.member && r.interest);
    for (const r of rows) all.push({ canton: s.canton, parliament: s.parliament, ...r });
    per.push({ canton: s.canton, parliament: s.parliament, declarations: rows.length, members: new Set(rows.map((r) => r.member)).size, source: s.page });
    console.log(`${s.canton}: ${rows.length} declarations · ${new Set(rows.map((r) => r.member)).size} members`);
  } catch (e) {
    console.error(`${s.canton}: ${String(e.message).slice(0, 100)}`);
    per.push({ canton: s.canton, parliament: s.parliament, declarations: 0, members: 0, error: String(e.message).slice(0, 120) });
  }
}

writeFileSync('public/data/cantonal_interests.json', JSON.stringify({
  schema: 'evidence-layer/cantonal@1',
  generated_at: new Date().toISOString(),
  what_this_is: 'The registers of members\' interest ties published as open data by the three cantons that publish one at all.',
  why_it_matters: 'Federal transparency rules do not reach the cantons, and most Swiss politics happens there. Six cantons legislated on campaign finance before the Confederation did — Ticino in 1998, Geneva 1999, Neuchâtel 2014, Fribourg and Schwyz 2018, Schaffhausen 2020 — and no canton keeps a lobby register; three publish their members\' declared interests, and nothing reads them together.',
  sources: SOURCES.map((s) => ({ canton: s.canton, parliament: s.parliament, url: s.url, page: s.page })),
  coverage: { cantons: per, declarations: all.length, members: new Set(all.map((r) => `${r.canton}|${r.member}`)).size },
  declarations: all,
}, null, 1));
console.log(`cantonal: ${all.length} declarations across ${per.filter((p) => p.declarations).length} cantons`);
