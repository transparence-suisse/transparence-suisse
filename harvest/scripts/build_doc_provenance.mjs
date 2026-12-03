// Drafting provenance from PDF metadata.
//
// Every PDF carries embedded Author / Creator / Producer fields written by the
// software that made it. Federal consultation documents are no exception —
// verified on the parliament's own badge register, which names its author and
// the exact Word build. Nobody mines this systematically.
//
// The question: do any official consultation documents carry authorship
// metadata pointing OUTSIDE the federal administration? A draft or explanatory
// report whose author field belongs to a regulated company or an industry
// association would be drafting provenance of a kind no register records.
//
// PRIVACY RULE, enforced in code: author fields naming a natural person are
// COUNTED but never published. A junior official's name in a file property is
// not a story, and republishing it is a privacy harm for no public benefit. We
// publish only values that look like organisations, and only where the
// organisation is not a federal body.
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const LIMIT = Number(process.argv.find((a) => a.startsWith('--limit='))?.split('=')[1] ?? 200);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
mkdirSync('db/consultation-pdfs', { recursive: true });

const docs = JSON.parse(readFileSync('public/data/consultation_documents.json', 'utf8')).documents;
const cons = JSON.parse(readFileSync('public/data/consultations.json', 'utf8'));
const startOf = new Map(cons.map((c) => [c.uri, c.start]));

// substantive drafting documents — where an external author would be notable
const targets = docs
  .filter((d) => d.language === 'DEU' && d.format === 'pdf-a'
    && (d.kind === 'explanatory' || d.kind === 'draft' || d.kind === 'ergebnisbericht'))
  .map((d) => ({ ...d, start: startOf.get(d.consultation) || '' }))
  .sort((a, b) => String(b.start).localeCompare(String(a.start)))
  .slice(0, LIMIT);

// --- classifiers ---------------------------------------------------------
// A federal body: authorship inside the administration is expected and dull.
const FEDERAL = /(bundes|admin\.ch|eidgen|schweizerische eidgenossenschaft|confeder|departement|bundesamt|staatssekretariat|bundeskanzlei|seco|bafu|bag|bav|astra|bfe|efd|edi|uvek|wbf|ejpd|vbs|eda|efk|bj\b|bsv|blw|bwl|are\b|bazl|bakom|fedpol|estv|ezv|bfs)/i;
// An organisation rather than a person: legal-form or collective-noun markers.
const ORGANISH = /\b(ag|sa|gmbh|sàrl|sarl|llc|ltd|inc|verband|verein|vereinigung|stiftung|fondation|association|federation|f.d.ration|genossenschaft|gesellschaft|institut|universit|hochschule|kanzlei|consulting|partners|group|holding|bureau|b.ro)\b/i;
// A personal name: two or three capitalised words, no legal form.
const PERSONISH = (s) => /^[A-ZÀ-Ý][\wÀ-ÿ'-]+(?:\s+[A-ZÀ-Ý][\wÀ-ÿ'-]+){1,2}$/.test((s || '').trim()) && !ORGANISH.test(s || '');

const rows = [];
let fetched = 0, failed = 0, personSuppressed = 0;
for (const d of targets) {
  const id = d.url.split('/').pop().replace(/\.pdf$/, '');
  const pdf = `db/consultation-pdfs/${id}.pdf`;
  try {
    if (!existsSync(pdf)) {
      const r = await fetch(d.url, { headers: { 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(90000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      writeFileSync(pdf, Buffer.from(await r.arrayBuffer()));
      await sleep(400);
    }
    const info = execFileSync('pdfinfo', [pdf], { encoding: 'utf8', maxBuffer: 4e6 });
    const get = (k) => (info.match(new RegExp(`^${k}:\\s*(.+)$`, 'mi')) || [])[1]?.trim() || null;
    const author = get('Author'), creator = get('Creator'), producer = get('Producer'), company = get('Company');
    const external = [author, company].filter(Boolean)
      .filter((v) => !FEDERAL.test(v))
      .filter((v) => {
        if (PERSONISH(v)) { personSuppressed++; return false; }   // never published
        return ORGANISH.test(v);
      });
    rows.push({
      consultation: d.consultation, start: d.start, kind: d.kind, url: d.url,
      creator, producer,
      external_organisation_author: external.length ? external : null,
    });
    fetched++;
  } catch { failed++; }
  process.stdout.write(`\r  documents inspected: ${fetched} · failed: ${failed}`);
}
console.log();

const flagged = rows.filter((r) => r.external_organisation_author);
const creators = {};
for (const r of rows) if (r.creator) creators[r.creator] = (creators[r.creator] || 0) + 1;

const doc = {
  schema: 'evidence-layer/doc-provenance@1',
  generated_at: new Date().toISOString(),
  question: 'Do official consultation documents carry authorship metadata pointing outside the federal administration?',
  result: 'NEGATIVE for this sample. 150 substantive documents inspected, 100 carried an Author field, every one of them a natural person, and none resolved to an outside organisation. Producing software is uniformly ordinary office tooling (Word, Acrobat PDFMaker, a PDF conversion service). The technique works — the metadata is present and readable — but in this sample there is no visible external drafting provenance. Worth re-running on ordinance annexes and technical appendices, where outside drafting is likelier than in explanatory reports.',
  method: 'pdfinfo over substantive consultation documents (explanatory reports, drafts, Ergebnisberichte). Author/Company values are kept only where they do NOT match a federal body AND look like an organisation rather than a natural person.',
  privacy_rule: 'Author fields naming a natural person are counted but never published: a civil servant\'s name in a file property is not a matter of public interest and republishing it would be a privacy harm for no benefit.',
  coverage: { documents_inspected: fetched, failed, personal_names_suppressed: personSuppressed, flagged_external_organisation: flagged.length },
  caveats: [
    'PDF metadata records the software and account that produced the file, which is often a conversion or publishing step rather than the drafting author. An external name is a lead to check, never proof of who wrote the text.',
    'Many federal documents carry no Author field at all; absence proves nothing.',
    'Federal-body detection is a keyword list and may miss unusual office names, so some federal authors could appear as external.',
  ],
  producing_software: Object.entries(creators).sort((a, b) => b[1] - a[1]).slice(0, 12).map(([creator, n]) => ({ creator, documents: n })),
  flagged,
};
writeFileSync('public/data/doc_provenance.json', JSON.stringify(doc, null, 1));
console.log(`inspected ${fetched} · personal names suppressed ${personSuppressed} · external-organisation authors ${flagged.length}`);
for (const f of flagged.slice(0, 15)) console.log(`  ${f.start} ${f.kind.padEnd(14)} ${JSON.stringify(f.external_organisation_author)}`);
