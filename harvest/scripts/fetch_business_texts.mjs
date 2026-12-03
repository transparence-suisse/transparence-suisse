// The full text of every parliamentary intervention.
//
// WHY: the Kazakhstan affair of 2015 — a PR agency drafted a Swiss National
// Councillor's interpellation on behalf of a foreign client — was uncovered by
// leaked e-mail correspondence. Nothing in any register showed it, and nothing
// would today. But an outside body that drafts one intervention rarely drafts
// only one: the observable trace of a coordinated campaign is the SAME TEXT
// appearing under several members' names, or the same reasoning recycled across
// sessions.
//
// Curia Vista publishes SubmittedText and ReasonText for every motion,
// interpellation, postulate and question. Nobody compares them to each other.
// This harvests them so that they can be.
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';

const ODATA = 'https://ws.parlament.ch/odata.svc';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const isoDate = (d) => (d && /\/Date\((-?\d+)/.test(d)) ? new Date(+RegExp.$1).toISOString().slice(0, 10) : null;
const PERIODS = (process.argv.find((a) => a.startsWith('--periods='))?.split('=')[1] || '52').split(',').map(Number);
mkdirSync('db/business-texts', { recursive: true });

const SELECT = ['BusinessShortNumber', 'BusinessType', 'BusinessTypeName', 'Title', 'SubmittedText',
  'ReasonText', 'SubmittedBy', 'SubmissionDate', 'SubmissionCouncilName', 'SubmissionSession',
  'SubmissionLegislativePeriod', 'ResponsibleDepartmentName', 'TagNames'].join(',');

// Connection: close — a kept-alive connection to this service carries a byte
// budget and starts truncating bodies once spent, which on a text-heavy entity
// shows up as silently shortened interventions rather than as an error.
async function page(period, skip, top) {
  const url = `${ODATA}/Business?$filter=${encodeURIComponent(`Language eq 'DE' and SubmissionLegislativePeriod eq ${period}`)}`
    + `&$select=${SELECT}&$top=${top}&$skip=${skip}&$format=json`;
  for (let attempt = 1; attempt <= 5; attempt++) {
    try {
      const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(120000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const d = (await r.json()).d;
      return Array.isArray(d) ? d : d.results;
    } catch (e) {
      if (attempt === 5) throw new Error(`period ${period} skip=${skip}: ${e.message}`);
      await sleep(2000 * attempt);
    }
  }
  return [];
}

const strip = (html) => String(html || '')
  .replace(/<[^>]+>/g, ' ')
  // one pass, so a decoded '&' is never decoded again (&amp;lt; stays &lt;)
  .replace(/&(nbsp|lt|gt|amp|quot|#\d+);/g, (_, e) => ({ nbsp: ' ', lt: '<', gt: '>', amp: '&', quot: '"' })[e] ?? String.fromCodePoint(+e.slice(1)))
  .replace(/\s+/g, ' ').trim();

for (const period of PERIODS) {
  const out = `db/business-texts/period_${period}.json`;
  if (existsSync(out)) { console.log(`period ${period}: cached`); continue; }
  const rows = [];
  const TOP = 200;
  for (let skip = 0; ; skip += TOP) {
    const batch = await page(period, skip, TOP);
    for (const x of batch) {
      const submitted = strip(x.SubmittedText);
      const reason = strip(x.ReasonText);
      if (!submitted && !reason) continue;            // Bundesrat business carries no author text
      rows.push({
        business: x.BusinessShortNumber,
        type: x.BusinessTypeName,
        title: strip(x.Title),
        submitted_by: x.SubmittedBy || null,
        council: x.SubmissionCouncilName || null,
        date: isoDate(x.SubmissionDate),
        session: x.SubmissionSession ?? null,
        period,
        department: x.ResponsibleDepartmentName || null,
        tags: x.TagNames || null,
        submitted_text: submitted,
        reason_text: reason,
      });
    }
    process.stdout.write(`\rperiod ${period}: ${skip + batch.length} scanned · ${rows.length} with text`);
    if (batch.length < TOP) break;
    await sleep(200);
  }
  process.stdout.write('\n');
  writeFileSync(out, JSON.stringify(rows, null, 1));
  console.log(`period ${period}: wrote ${rows.length} interventions`);
}

const all = PERIODS.flatMap((p) => JSON.parse(readFileSync(`db/business-texts/period_${p}.json`, 'utf8')));
console.log(`total: ${all.length} interventions with author text across periods ${PERIODS.join(', ')}`);
const byType = {};
for (const r of all) byType[r.type] = (byType[r.type] || 0) + 1;
console.log(Object.entries(byType).sort((a, b) => b[1] - a[1]).map(([k, v]) => `  ${String(v).padStart(5)} ${k}`).join('\n'));
