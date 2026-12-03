// Follow the money the other way: what the state pays, and to whom.
//
// Every influence register in this project asks who is paying to reach the
// state. Federal procurement asks the reverse — which private bodies the state
// itself pays, and which departments pay them. Journalists have used that
// direction for a long time: a firm that advises a ministry and lobbies it is
// on both sides of the same file, and neither register mentions the other.
//
// Switzerland publishes every central-administration contract above CHF 50,000
// as a spreadsheet per year: department, administrative unit, supplier,
// procurement object, procedure, dates and value. Nobody joins it to the
// lobbying registers.
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { readWorkbook } from './lib/xlsx.mjs';
import { withholdNaturalPersons, PRIVACY_NOTE } from './lib/procurement_privacy.mjs';

const CKAN = 'https://ckan.opendata.swiss/api/3/action/package_search';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
mkdirSync('db/procurement', { recursive: true });

const getJson = (url) => JSON.parse(execFileSync('curl', ['-sSL', '--max-time', '90', '-A', UA, url], { encoding: 'utf8', maxBuffer: 64e6 }));

// The catalogue lists the same file under several years, so the year is taken
// from the workbook's own sheet name ("Vertragsdaten 2023") rather than from
// the package title. Self-describing beats self-reported.
const search = getJson(`${CKAN}?q=${encodeURIComponent('Beschaffungen ab 50 000 Franken')}&rows=40`);
const urls = new Set();
for (const r of search?.result?.results || []) {
  const title = r.title?.de || r.title?.en || r.name || '';
  if (!/beschaffung/i.test(title)) continue;
  for (const res of r.resources || []) {
    const u = res.download_url || res.url || '';
    if (/\.xlsx?$/i.test(u)) urls.add(u);
  }
}
console.log(`catalogue: ${urls.size} distinct spreadsheets`);

const num = (v) => { const n = Number(String(v).replace(/[^\d.-]/g, '')); return Number.isFinite(n) ? n : null; };
const date = (v) => { const m = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(String(v).trim()); return m ? `${m[3]}-${m[2]}-${m[1]}` : null; };

const contracts = [];
const seen = new Set();
let files = 0;
for (const url of urls) {
  const id = url.split('/').pop();
  const file = `db/procurement/${id}`;
  try {
    if (!existsSync(file)) execFileSync('curl', ['-sSL', '--max-time', '180', '-A', UA, '-o', file, url], { stdio: ['ignore', 'pipe', 'pipe'] });
    const sheets = readWorkbook(readFileSync(file));
    files++;
    for (const sheet of sheets) {
      // German sheets only: the same table is published three times, once per
      // language, and reading all three would triple every supplier.
      if (!/vertragsdaten|nachpublikation/i.test(sheet.name)) continue;
      // The 2021 workbook names its sheet "Bekanntgabe Vertragsdaten" with no
      // year at all, so the reporting year falls back to the contract start.
      const sheetYear = (/(\d{4})/.exec(sheet.name) || [])[1];
      // The header is not on row 0: the sheet opens with a title banner.
      const hi = sheet.rows.findIndex((r) => r.some((c) => /^Departement$/i.test(String(c).trim())));
      if (hi < 0) continue;
      const h = sheet.rows[hi].map((c) => String(c).toLowerCase().trim());
      const col = (...names) => {
        for (const n of names) { const i = h.findIndex((x) => x.startsWith(n.toLowerCase())); if (i >= 0) return i; }
        return -1;
      };
      const iDep = col('departement'), iUnit = col('verwaltungseinheit'), iSup = col('lieferant');
      const iPlace = col('ort'), iZip = col('postleitzahl'), iObj = col('beschaffungsgegenstand');
      const iProc = col('vergabeverfahren'), iFrom = col('vertragsbeginn'), iTo = col('vertragsende');
      const iVal = col('auftragsvolumen');
      if (iSup < 0 || iVal < 0) continue;
      for (const r of sheet.rows.slice(hi + 1)) {
        const supplier = String(r[iSup] || '').trim();
        const value = num(r[iVal]);
        if (!supplier || value === null) continue;
        const key = `${supplier}|${r[iUnit]}|${r[iFrom]}|${value}`;
        if (seen.has(key)) continue;          // the same contract appears in several published files
        seen.add(key);
        const from = date(r[iFrom]);
        contracts.push({
          year: sheetYear ? +sheetYear : (from ? +from.slice(0, 4) : null),
          department: String(r[iDep] || '').trim() || null,
          unit: String(r[iUnit] || '').trim() || null,
          supplier,
          zip: String(r[iZip] || '').trim() || null,
          place: String(r[iPlace] || '').trim() || null,
          object: String(r[iObj] || '').trim() || null,
          procedure: String(r[iProc] || '').trim() || null,
          from, to: date(r[iTo]),
          value_chf: Math.round(value),
          publication: /nachpublikation/i.test(sheet.name) ? 'late' : 'regular',
        });
      }
    }
  } catch (e) {
    console.error(`  ! ${id}: ${String(e.message).slice(0, 90)}`);
  }
}

const priv = withholdNaturalPersons(contracts);
contracts.splice(0, contracts.length, ...priv.contracts);
contracts.sort((a, b) => ((b.year || 0) - (a.year || 0)) || (b.value_chf - a.value_chf));
const years = [...new Set(contracts.map((c) => c.year).filter(Boolean))].sort();
const doc = {
  schema: 'evidence-layer/procurement@1',
  generated_at: new Date().toISOString(),
  legal_basis: 'Art. 48 BöB / Art. 27 VöB: the central federal administration publishes every contract above CHF 50,000, once a year.',
  source: 'https://www.bkb.admin.ch (via opendata.swiss)',
  privacy: PRIVACY_NOTE,
  coverage: {
    spreadsheets_read: files,
    contracts: contracts.length,
    years,
    suppliers: new Set(contracts.filter((c) => c.supplier).map((c) => c.supplier)).size,
    suppliers_withheld_contracts: priv.withheld,
    suppliers_withheld_chf: priv.withheld_chf,
    total_chf: contracts.reduce((s, c) => s + c.value_chf, 0),
  },
  contracts,
};
writeFileSync('public/data/procurement.json', JSON.stringify(doc, null, 1));
console.log(`procurement: ${contracts.length} contracts · ${doc.coverage.suppliers} suppliers · years ${years.join(', ')} · CHF ${doc.coverage.total_chf.toLocaleString('de-CH')}`);
