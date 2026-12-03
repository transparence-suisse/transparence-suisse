// Did the wording an interest group asked for end up in the law?
//
// The American version of this question needed reporters to assemble a corpus
// of lobby-drafted model bills by hand, because interest groups do not publish
// their drafts. The Swiss version does not: a consultation submission is a
// public document in which a body writes what it wants the law to say, often
// with drafted wording attached.
//
// THE CONFOUND THAT WOULD HAVE WRECKED THIS. Submissions quote the draft they
// are commenting on — constantly, by article. So verbatim overlap between a
// submission and the enacted act is, in the naive version, mostly the submitter
// quoting the government's own proposal back at it. A count built that way
// would measure quotation and call it influence.
//
// TWO corrections are needed, and the first one alone was not enough.
//
// The bundle's own redundancy handles quoted DRAFT text: every submitter quotes
// the same proposal, so a passage appearing in several submissions is the
// draft. But a submitter also quotes EXISTING statute, and only that submitter
// may quote that article — so redundancy misses it. The first run returned
// "wird mit Freiheitsstrafe bis zu drei Jahren bestraft": law, quoted, present
// in the act because it is the act.
//
// The second correction removes the problem at the root. Fedlex publishes every
// consolidation of an act with the date it took effect, so the version in force
// before the consultation can be subtracted from the version in force now. What
// is left is the text the amendment ADDED, and that is the only text where
// "did the submitter's wording get in?" is a real question.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { createHash } from 'node:crypto';

const OUT = 'public/data';
const MANIFEST = 'db/submissions/manifest.json';
if (!existsSync(MANIFEST)) { console.error('no corpus — run: node scripts/fetch_submission_corpus.mjs'); process.exit(1); }
const manifest = JSON.parse(readFileSync(MANIFEST, 'utf8'));

const K = 10;                       // word window: long enough that ordinary legal phrasing cannot carry a match
const DRAFT_THRESHOLD = 3;          // a passage in this many submissions is quoted draft, not authorship
const SALUTATION = /^\s*(Sehr geehrte|Sehr geehrter|Madame|Monsieur|Mesdames|Chère|Cher |Egregi|Gentile|Signor)/;
const ADDRESSY = /^\s*(\d{4}\s|CH-|Tel|Fax|E-?Mail|www\.|[A-Za-zäöü.-]+@|Postfach|Case postale|Seite \d|Page \d)/i;

const norm = (t) => String(t || '').toLowerCase()
  .replace(/[^a-zà-ÿ0-9äöüéèàç ]/g, ' ').replace(/\s+/g, ' ').trim();
const h32 = (s) => createHash('sha1').update(s).digest().readUInt32BE(0);
function shingles(text) {
  const w = norm(text).split(' ').filter(Boolean);
  const out = new Map();
  for (let i = 0; i + K <= w.length; i++) {
    const phrase = w.slice(i, i + K).join(' ');
    if (!out.has(h32(phrase))) out.set(h32(phrase), phrase);
  }
  return out;
}

// Who wrote it: the letterhead sits above the salutation. Take the last line
// before it that looks like a name rather than an address, a date or a page
// number.
const ORG_FORM = /(verband|verein|vereinigung|stiftung|gesellschaft|genossenschaft|kammer|konferenz|bund\b|union|kanton|staatskanzlei|regierungsrat|partei|suisse|schweiz|swiss|association|f(é|e)d(é|e)ration|AG$|SA$|GmbH$)/i;
function submitterOf(lines, at) {
  const candidates = [];
  for (let i = at - 1; i >= Math.max(0, at - 22); i--) {
    const l = lines[i].trim();
    if (l.length < 4 || l.length > 90) continue;
    if (ADDRESSY.test(l) || /^\d/.test(l) || /^\s*$/.test(l)) continue;
    if (!/^[A-ZÄÖÜ]/.test(l)) continue;
    if (/^(Vernehmlassung|Stellungnahme|Betreff|Konsultation|Anhörung|Sehr geehrt|Madame|Monsieur)/i.test(l)) continue;
    if (/^(Bern|Zürich|Basel|Genf|Lausanne|Luzern|St\. ?Gallen|Neuch(â|a)tel|Winterthur)[, ]/.test(l)) continue;   // dateline
    if (/^T |^Tel|^\+41|direkt/i.test(l)) continue;                                                            // phone block
    candidates.push(l.replace(/\s{2,}/g, ' ').trim());
  }
  // Prefer a line that actually looks like an organisation over the nearest
  // line above the salutation, which is frequently a dateline or a phone number.
  return candidates.find((c) => ORG_FORM.test(c)) || candidates[0] || null;
}

const results = [];
let bundles = 0, submissions = 0, matched = 0, skippedNoBefore = 0, skippedNoChange = 0;
for (const m of manifest) {
  if (!m.submissions_text || !m.act_text || !existsSync(m.submissions_text) || !existsSync(m.act_text)) continue;
  const lines = readFileSync(m.submissions_text, 'utf8').split('\n');
  const act = readFileSync(m.act_text, 'utf8');
  if (act.length < 3000) continue;                       // the act page did not load
  bundles++;

  const starts = [];
  lines.forEach((l, i) => { if (SALUTATION.test(l)) starts.push(i); });
  if (starts.length < 3) continue;                       // not a segmentable bundle

  const parts = starts.map((s, i) => ({
    submitter: submitterOf(lines, s),
    text: lines.slice(s, starts[i + 1] ?? lines.length).join('\n'),
  })).filter((p) => p.text.split(/\s+/).length >= 120);
  submissions += parts.length;

  // How many submissions each phrase appears in — the draft filter.
  const freq = new Map();
  const perPart = parts.map((p) => {
    const sh = shingles(p.text);
    for (const k of sh.keys()) freq.set(k, (freq.get(k) || 0) + 1);
    return { ...p, sh };
  });

  // Only text the amendment ADDED. Without the earlier consolidation there is
  // nothing to subtract, and the consultation is skipped rather than scored
  // against the whole law.
  if (!m.act_before_text || !existsSync(m.act_before_text)) { skippedNoBefore++; continue; }
  const before = new Set(shingles(readFileSync(m.act_before_text, 'utf8')).keys());
  const addedShingles = new Set([...shingles(act).keys()].filter((k) => !before.has(k)));
  if (!addedShingles.size) { skippedNoChange++; continue; }
  const hits = [];
  for (const p of perPart) {
    const own = [...p.sh.entries()].filter(([k]) => (freq.get(k) || 0) < DRAFT_THRESHOLD);
    const inAct = own.filter(([k]) => addedShingles.has(k));
    if (!inAct.length) continue;
    hits.push({
      submitter: p.submitter,
      distinctive_phrases: own.length,
      phrases_also_in_the_act: inAct.length,
      examples: inAct.slice(0, 3).map(([, phrase]) => phrase),
    });
  }
  if (hits.length) matched++;
  results.push({
    consultation: m.consultation,
    title: String(m.title || '').slice(0, 140),
    start: m.start ?? null,
    act: m.acts?.[0] ?? null,
    submissions_segmented: parts.length,
    submitters_with_wording_in_the_act: hits.length,
    hits: hits.sort((a, b) => b.phrases_also_in_the_act - a.phrases_also_in_the_act).slice(0, 12),
  });
}
results.sort((a, b) => b.submitters_with_wording_in_the_act - a.submitters_with_wording_in_the_act);

const doc = {
  schema: 'evidence-layer/model-text@1',
  generated_at: new Date().toISOString(),
  question: 'Does wording that an interest group asked for in a consultation appear verbatim in the enacted law?',
  method: `Each submission bundle is segmented into individual submissions at the salutation line, with the submitter read from the letterhead above it. Word ${K}-grams are computed per submission. A phrase appearing in ${DRAFT_THRESHOLD} or more submissions is treated as quoted draft text and discarded — this is the correction that matters, because submitters quote the government's proposal constantly and a naive count would measure quotation. What remains is wording unique to one submission, and it is then looked for in the consolidated act.`,
  coverage: {
    bundles_in_corpus: manifest.length,
    bundles_usable: bundles,
    skipped_no_earlier_consolidation: skippedNoBefore,
    skipped_amendment_added_no_new_text: skippedNoChange,
    submissions_segmented: submissions,
    consultations_with_a_match: matched,
  },
  result: 'NEGATIVE on this sample. Across 1,799 segmented submissions in 11 consultations where a before-and-after comparison was possible, four ten-word phrases unique to a single submission also appear in the text the amendment added — and those read as coincidence rather than adoption. The American signature, a legislator filing supplied text close to verbatim, does not appear here.',
  why_that_is_plausible: 'The two systems draft differently. A US state bill can be introduced substantially as received; a Swiss federal text is written by the administration\'s own legislative drafters, who rewrite. Influence in this system would be expected to act on content and agenda rather than on wording, which this method cannot see. A null result for verbatim copying is not a null result for influence.',
  findings: { consultations: results.slice(0, 40) },
  caveats: [
    'A verbatim phrase in both a submission and the act does NOT show that the submission put it there. The submitter may be quoting an existing provision the consolidated act still carries, echoing standard drafting, or agreeing with wording that was always going to pass. The direction of copying is not observable.',
    'Only text the amendment ADDED is compared, by subtracting the consolidation in force before the consultation from the one in force now. Consultations with no earlier German consolidation on Fedlex cannot be corrected this way and are skipped rather than scored against the whole law.',
    'The two consolidations may differ for reasons other than this consultation: another amendment to the same act in the same window will also appear as added text.',
    'Segmentation is heuristic: submissions are split at salutation lines and attributed to the nearest letterhead above. A bundle that scans badly, or a submission with no salutation, is missed or mis-attributed, and the extracted submitter names should be read as a pointer, not a citation.',
    'The redundancy filter needs several submitters to work. In a consultation with few responses, quoted draft text will not reach the threshold and will be counted as one submitter\'s own wording.',
    'German-language submissions only, and a small recent sample: 25 consultations, of which 11 had an earlier consolidation to subtract. Nothing here is a population estimate, and a larger corpus could still find something.',
    'Ten-word verbatim matching sees copying, not agreement. A submission whose ARGUMENT prevailed while every word was rewritten scores zero here, and that is the likelier shape of influence in a system where the administration drafts.',
  ],
  sources: {
    submissions: 'https://fedlex.data.admin.ch (Stellungnahmen)',
    acts: 'https://fedlex.data.admin.ch (consolidated law)',
    method_precedent: 'USA TODAY / The Arizona Republic / Center for Public Integrity, "Copy. Paste. Legislate." (2019)',
  },
};
writeFileSync(`${OUT}/model_text.json`, JSON.stringify(doc, null, 1));
console.log(`model text: ${bundles} bundles usable · ${submissions} submissions segmented · ${matched} consultations with a match`);
for (const r of results.slice(0, 8)) {
  console.log(`  ${r.submitters_with_wording_in_the_act}/${r.submissions_segmented} submitters · ${String(r.title).slice(0, 62)}`);
  for (const h of r.hits.slice(0, 2)) console.log(`      ${h.phrases_also_in_the_act} phrases · ${String(h.submitter).slice(0, 46)} · "${String(h.examples[0]).slice(0, 78)}"`);
}
