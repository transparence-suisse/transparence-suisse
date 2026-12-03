// The Swiss "Copy. Paste. Legislate." corpus.
//
// USA TODAY, the Arizona Republic and the Center for Public Integrity compared
// a million state bills against 2,100 lobby-drafted model bills and found
// 10,000 copies, 2,100 of them enacted. The hard part of that investigation was
// building the model corpus: reporters had to find the drafts by searching
// interest-group websites and interviewing lobbyists, because the groups do not
// publish them.
//
// In Switzerland that corpus is official. A consultation submission is a
// document in which an interest group writes, in public and on the record,
// exactly what it wants the law to say — often including drafted wording.
// Transparency International notes that lobbyists send "teilweise gar bereits
// ausgearbeitete Formulierungsvorschläge".
//
// This downloads submissions and the consolidated act each consultation fed
// into, so the two can be compared.
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const LIMIT = +(process.argv.find((a) => a.startsWith('--limit='))?.split('=')[1] || 25);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
mkdirSync('db/submissions', { recursive: true });
mkdirSync('db/acts', { recursive: true });

const docs = JSON.parse(readFileSync('public/data/consultation_documents.json', 'utf8')).documents;
const cons = JSON.parse(readFileSync('public/data/consultations.json', 'utf8'));
const byUri = new Map(cons.map((c) => [c.uri, c]));

// Newest first: recent consultations are likelier to have a clean text layer,
// and a match in a recent act is checkable against a law still in force.
const targets = docs
  .filter((d) => d.kind === 'submissions' && d.language === 'DEU' && byUri.get(d.consultation)?.acts?.length)
  .map((d) => ({ ...d, c: byUri.get(d.consultation) }))
  .sort((a, b) => String(b.c.start ?? b.c.uri).localeCompare(String(a.c.start ?? a.c.uri)))
  .slice(0, LIMIT);
console.log(`targets: ${targets.length} consultations with a German submission bundle and a linked act`);

const strip = (html) => String(html)
  .replace(/<(script|style)[\s\S]*?<\/\1>/gi, ' ').replace(/<[^>]+>/g, ' ')
  // one pass, so a decoded '&' is never decoded again (&amp;lt; stays &lt;)
  .replace(/&(nbsp|lt|gt|amp|quot|#\d+);/g, (_, e) => ({ nbsp: ' ', lt: '<', gt: '>', amp: '&', quot: '"' })[e] ?? String.fromCodePoint(+e.slice(1)))
  .replace(/\s+/g, ' ').trim();

const manifest = [];
let subOk = 0, actOk = 0, beforeOk = 0, failed = 0;
for (const [i, t] of targets.entries()) {
  const id = t.consultation.replace(/^https?:\/\//, '').replace(/[^\w]+/g, '_');
  const pdf = `db/submissions/${id}.pdf`;
  const txt = `db/submissions/${id}.txt`;
  const actFile = `db/acts/${id}.txt`;
  const beforeFile = `db/acts/${id}__before.txt`;
  const entry = { consultation: t.consultation, title: t.c.title_de, start: t.c.start, acts: t.c.acts, submissions_url: t.url };
  try {
    if (!existsSync(txt)) {
      if (!existsSync(pdf)) {
        execFileSync('curl', ['-sSL', '--max-time', '300', '-A', UA, '-o', pdf, t.url], { stdio: ['ignore', 'pipe', 'pipe'] });
        await sleep(300);
      }
      writeFileSync(txt, execFileSync('pdftotext', ['-layout', pdf, '-'], { encoding: 'utf8', maxBuffer: 256e6 }));
    }
    entry.submissions_text = txt;
    subOk++;
  } catch (e) { entry.submissions_error = String(e.message).slice(0, 90); failed++; }

  // TWO versions of the act, not one.
  //
  // Matching a submission against the consolidated law finds the submitter
  // QUOTING the law, not the law adopting the submitter. The first run of this
  // returned phrases like "wird mit Freiheitsstrafe bis zu drei Jahren
  // bestraft" — existing statute, quoted in a submission, present in the act
  // because it is the act. The consolidated text contains decades of wording
  // anyone might cite.
  //
  // Fedlex publishes every consolidation of an act with the date it took
  // effect. Taking the last one in force BEFORE the consultation and the
  // latest one now, the difference is what the amendment added — and that is
  // the only text where "did the submitter's wording get in?" is a real
  // question. Fetching the ELI itself returns the single-page application:
  // nine bytes of JavaScript shell.
  const consolidation = async (beforeDate) => {
    const filter = beforeDate ? `FILTER(?date < "${beforeDate}"^^<http://www.w3.org/2001/XMLSchema#date>)` : '';
    const q = `PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?date ?file WHERE {
  ?consol jolux:isMemberOf <${t.c.acts[0]}> ; jolux:isRealizedBy ?e ; jolux:dateApplicability ?date .
  ?e jolux:language <http://publications.europa.eu/resource/authority/language/DEU> ; jolux:isEmbodiedBy ?m .
  ?m jolux:isExemplifiedBy ?file .
  FILTER(CONTAINS(STR(?file),'/html/')) ${filter}
} ORDER BY DESC(?date) LIMIT 1`;
    const res = JSON.parse(execFileSync('curl', ['-sSL', '--max-time', '120', '-A', UA,
      '-H', 'Accept: application/sparql-results+json', '--data-urlencode', `query=${q}`,
      'https://fedlex.data.admin.ch/sparqlendpoint'], { encoding: 'utf8', maxBuffer: 32e6 }));
    const b = res.results.bindings[0];
    return b ? { url: b.file.value, date: b.date?.value ?? null } : null;
  };
  const grab = async (target, spec) => {
    if (existsSync(target)) return true;
    if (!spec) return false;
    const text = strip(execFileSync('curl', ['-sSL', '--max-time', '180', '-A', UA, spec.url], { encoding: 'utf8', maxBuffer: 128e6 }));
    if (text.length < 3000) return false;
    writeFileSync(target, text);
    await sleep(250);
    return true;
  };
  try {
    const after = await consolidation(null);
    const before = await consolidation(t.c.start || after?.date || null);
    if (await grab(actFile, after)) { entry.act_text = actFile; entry.act_url = after?.url; entry.act_date = after?.date; actOk++; }
    if (before && before.url !== after?.url && await grab(beforeFile, before)) { entry.act_before_text = beforeFile; entry.act_before_date = before.date; beforeOk++; }
  } catch (e) { entry.act_error = String(e.message).slice(0, 90); }
  manifest.push(entry);
  process.stdout.write(`\r  ${i + 1}/${targets.length} · submissions ${subOk} · acts ${actOk} · earlier versions ${beforeOk} · failed ${failed}`);
}
process.stdout.write('\n');
writeFileSync('db/submissions/manifest.json', JSON.stringify(manifest, null, 1));
console.log(`corpus: ${subOk} submission bundles, ${actOk} act texts, ${beforeOk} earlier consolidations, ${failed} failures`);
