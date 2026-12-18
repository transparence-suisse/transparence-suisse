// A minimal XLSX reader — enough to read the Federal Audit Office's political
// finance disclosures and nothing more.
//
// Why not a library: the project carries two runtime dependencies on purpose,
// and these workbooks use exactly one feature set — inline strings, no shared
// string table, no formulas, no styles that change a value. Forty lines of
// parsing is a smaller liability than a spreadsheet library, and it fails loudly
// on anything it does not understand rather than silently returning a blank
// sheet, which is the failure mode that matters when the output is a claim
// about who paid for a campaign.
import { unzipSync } from 'fflate';

const dec = new TextDecoder();
const unescapeXml = (s) => s
  .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"')
  .replace(/&apos;/g, "'").replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n))
  .replace(/&amp;/g, '&');

const colOf = (ref) => {
  const m = /^([A-Z]+)/.exec(ref || '');
  if (!m) return 0;
  let n = 0;
  for (const ch of m[1]) n = n * 26 + (ch.charCodeAt(0) - 64);
  return n - 1;
};

/** Read every sheet of an XLSX buffer as { name, rows: string[][] }. */
export function readWorkbook(buf) {
  const zip = unzipSync(buf);
  const wb = zip['xl/workbook.xml'] ? dec.decode(zip['xl/workbook.xml']) : '';
  const rels = zip['xl/_rels/workbook.xml.rels'] ? dec.decode(zip['xl/_rels/workbook.xml.rels']) : '';
  // Attribute order is not fixed in this format: the Audit Office's exporter
  // writes Target before Id, and a regex that assumed the other order matched
  // nothing and reported "no worksheets" on a perfectly valid workbook.
  const target = new Map();
  for (const m of rels.matchAll(/<Relationship\b([^>]*)\/?>/g)) {
    const id = /Id="([^"]+)"/.exec(m[1])?.[1];
    const t = /Target="([^"]+)"/.exec(m[1])?.[1];
    if (id && t) target.set(id, t.replace(/^\/?xl\//, '').replace(/^\.\//, ''));
  }
  // Shared strings are absent from these files but a workbook that grows one
  // must not silently read as blank.
  const shared = [];
  if (zip['xl/sharedStrings.xml']) {
    for (const m of dec.decode(zip['xl/sharedStrings.xml']).matchAll(/<si>([\s\S]*?)<\/si>/g)) {
      shared.push([...m[1].matchAll(/<t[^>]*>([\s\S]*?)<\/t>/g)].map((t) => unescapeXml(t[1])).join(''));
    }
  }

  const sheets = [];
  for (const m of wb.matchAll(/<sheet\b([^>]*)>/g)) {
    const name = /name="([^"]*)"/.exec(m[1])?.[1];
    const rid = /r:id="([^"]+)"/.exec(m[1])?.[1];
    if (!name || !rid) continue;
    const path = `xl/${target.get(rid) || ''}`;
    if (!zip[path]) continue;
    const xml = dec.decode(zip[path]);
    const rows = [];
    for (const r of xml.matchAll(/<row[^>]*>([\s\S]*?)<\/row>/g)) {
      const cells = [];
      for (const c of r[1].matchAll(/<c([^>]*)>([\s\S]*?)<\/c>/g)) {
        const ref = /r="([A-Z]+\d+)"/.exec(c[1])?.[1];
        const type = /t="([^"]+)"/.exec(c[1])?.[1];
        let value = '';
        if (type === 'inlineStr') {
          value = [...c[2].matchAll(/<t[^>]*>([\s\S]*?)<\/t>/g)].map((t) => unescapeXml(t[1])).join('');
        } else if (type === 's') {
          value = shared[+(/<v>(\d+)<\/v>/.exec(c[2])?.[1] ?? -1)] ?? '';
        } else {
          value = unescapeXml(/<v>([\s\S]*?)<\/v>/.exec(c[2])?.[1] ?? '');
        }
        cells[colOf(ref)] = value;
      }
      rows.push([...cells].map((x) => x ?? ''));
    }
    sheets.push({ name: unescapeXml(name), rows });
  }
  if (!sheets.length) throw new Error('no worksheets found — the workbook format is not the one this reader handles');
  return sheets;
}

// A date cell as ISO yyyy-mm-dd. The federal procurement lists wrote "24.06.2024" as text up to 2024 and
// Excel serial numbers (46006 = 2025-12-15, days since 1899-12-30) from 2025 on; both are read.
export function cellDate(v) {
  const t = String(v ?? '').trim();
  const m = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(t);
  if (m) return `${m[3]}-${m[2]}-${m[1]}`;
  if (/^\d{5}(\.\d+)?$/.test(t)) {
    const n = Math.floor(Number(t));
    if (n >= 20000 && n <= 80000) return new Date(Date.UTC(1899, 11, 30) + n * 86400000).toISOString().slice(0, 10);
  }
  return null;
}
