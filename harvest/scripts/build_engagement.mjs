// Invited, heard — and actually engaged with.
//
// The participation work established two of the three steps: who the state
// invites into a consultation, and who bothers to submit. This is the third and
// the one that decides anything. An Ergebnisbericht lists everyone who wrote
// in, and then discusses a much smaller number of them. A body that appears
// only in the list contributed a line in an appendix; a body whose name recurs
// through the argument is one the administration is answering.
//
// The measure is deliberately crude and stated as such: how many times a
// respondent's name or abbreviation appears in the report OUTSIDE the list of
// submissions. It cannot tell agreement from rejection — being argued against
// counts the same as being agreed with — and that is the right property for
// this question, which is about whose position had to be addressed at all.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const LIMIT = +(process.argv.find((a) => a.startsWith('--limit='))?.split('=')[1] || 600);
const res = JSON.parse(readFileSync('public/data/respondents.json', 'utf8'));

const LIST_HEADING = /Verzeichnis der Eingaben|Liste der Eingaben|Eingegangene Stellungnahmen|Liste der (Vernehmlassungsteilnehmer|Teilnehmer)|Teilnehmerverzeichnis|Liste des organismes ayant r.pondu|Liste des participants|Elenco dei partecipanti/i;

// Abbreviations that are words, legal forms, or Roman numerals in their own
// right. Counting "AG" would score every Aktiengesellschaft in the document as
// a mention of canton Aargau.
const UNUSABLE_ABBR = /^(AG|SA|GL|BE|BS|BL|SG|SZ|SO|TG|UR|VS|VD|ZG|ZH|AI|AR|FR|GE|GR|JU|LU|NE|NW|OW|SH|TI|II|III|IV|VI|VII|IX|XI|EU|CH|ID|IT|DE|EN|FR)$/;
const esc = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// A distinctive fragment of the organisation's name: the longest word that is
// not a structural or geographic filler. Matching the whole legal name would
// find almost nothing, because reports use short forms.
const FILLER = new Set(['schweiz', 'schweizer', 'schweizerische', 'schweizerischer', 'schweizerischen', 'suisse',
  'svizzera', 'verband', 'verein', 'vereinigung', 'association', 'federation', 'dachverband', 'fachverband',
  'organisation', 'stiftung', 'fondation', 'gesellschaft', 'genossenschaft', 'konferenz', 'kommission',
  'kanton', 'canton', 'staatskanzlei', 'regierungsrat', 'departement', 'bundesamt', 'sekretariat', 'gruppe',
  'union', 'partei', 'nationale', 'national', 'schweizerisch']);
// Common policy nouns are not identifiers. "Verband der Schweizer Unternehmen"
// reduces to "Unternehmen", which appears in every second sentence of an
// economic consultation report and scored the body 395 mentions across eight
// documents — a measure of the German language, not of engagement.
const COMMON = new Set(['unternehmen', 'arbeitgeber', 'arbeitnehmer', 'gemeinden', 'gemeinde', 'kantone',
  'personen', 'wirtschaft', 'gesundheit', 'bildung', 'versicherung', 'versicherungen', 'behoerden', 'behörden',
  'organisationen', 'betriebe', 'patienten', 'patientinnen', 'konsumenten', 'konsumentinnen', 'studierende',
  'arbeitgeberinnen', 'arbeitnehmerinnen', 'gemeinwesen', 'institutionen', 'unternehmerinnen', 'angestellte',
  'mitarbeitende', 'bevoelkerung', 'bevölkerung', 'wirtschaftlichen', 'gesundheitswesen', 'landwirtschaft',
  'versicherer', 'krankenkassen', 'pensionskassen', 'hochschulen', 'universitaeten', 'universitäten']);
function distinctive(name) {
  const words = String(name).split(/[^A-Za-zÀ-ÿ0-9]+/).filter(Boolean);
  const cand = words.filter((w) => w.length >= 6 && !FILLER.has(w.toLowerCase()) && !COMMON.has(w.toLowerCase()));
  if (!cand.length) return null;
  return cand.sort((a, b) => b.length - a.length)[0];
}

const perConsultation = [];
const byCategory = new Map();
let processed = 0, skippedNoPdf = 0, skippedNoList = 0;

for (const c of res.per_consultation.slice(0, LIMIT)) {
  if (!c.report_url || !c.names?.length) continue;
  const id = c.report_url.split('/').pop().replace(/\.pdf$/, '');
  const pdf = `db/consultation-pdfs/${id}.pdf`;
  if (!existsSync(pdf)) { skippedNoPdf++; continue; }
  let lines;
  try {
    lines = execFileSync('pdftotext', ['-layout', pdf, '-'], { encoding: 'utf8', maxBuffer: 96e6 }).split('\n');
  } catch { skippedNoPdf++; continue; }

  // Bound the list block exactly as the respondent extractor does, then take
  // everything else as the discussion. A respondent counted inside its own list
  // entry would score a mention for having submitted, which is the thing this
  // measure exists to distinguish itself from.
  const start = lines.findIndex((l) => LIST_HEADING.test(l));
  if (start < 0) { skippedNoList++; continue; }
  let end = lines.length;
  let misses = 0;
  for (let i = start + 1; i < lines.length; i++) {
    if (!lines[i].trim()) continue;
    const short = lines[i].trim().length <= 90 && /^[A-ZÀ-ÝÄÖÜ]/.test(lines[i].trim());
    if (short) misses = 0; else misses++;
    if (misses >= 25) { end = i; break; }
  }
  const body = lines.slice(0, start).concat(lines.slice(end)).join('\n');
  const words = body.split(/\s+/).filter(Boolean).length;
  if (words < 400) { skippedNoList++; continue; }   // the report is essentially only a list

  const scored = [];
  for (const r of c.names) {
    // One identifier per respondent, abbreviation first. Counting both double-
    // counts every sentence that writes "economiesuisse (Verband der Schweizer
    // Unternehmen)" and mixes a precise signal with a noisy one.
    let n = 0;
    const abbr = r.abbreviation && r.abbreviation.length >= 2 && !UNUSABLE_ABBR.test(r.abbreviation) ? r.abbreviation : null;
    const d = abbr ? null : distinctive(r.name);
    if (abbr) n = (body.match(new RegExp(`(?<![A-Za-zÀ-ÿ])${esc(abbr)}(?![A-Za-zÀ-ÿ])`, 'g')) || []).length;
    else if (d) n = (body.match(new RegExp(`(?<![A-Za-zÀ-ÿ])${esc(d)}`, 'gi')) || []).length;
    scored.push({ name: r.name, category: r.category || 'unclassified', mentions: n, matched_on: abbr ? 'abbreviation' : d ? 'name' : null, matchable: !!(abbr || d) });
  }
  const matchable = scored.filter((s) => s.matchable);
  if (!matchable.length) { skippedNoList++; continue; }
  processed++;

  for (const s of matchable) {
    const k = s.category;
    if (!byCategory.has(k)) byCategory.set(k, { category: k, respondents: 0, discussed: 0, mentions: 0 });
    const e = byCategory.get(k);
    e.respondents++; e.mentions += s.mentions;
    if (s.mentions > 0) e.discussed++;
  }
  perConsultation.push({
    consultation: c.consultation, start: c.start, title: String(c.title || '').slice(0, 120),
    report_url: c.report_url,
    body_words: words,
    respondents: matchable.length,
    discussed_in_the_body: matchable.filter((s) => s.mentions > 0).length,
    top: scored.filter((s) => s.mentions > 0).sort((a, b) => b.mentions - a.mentions).slice(0, 8)
      .map((s) => ({ name: s.name, category: s.category, mentions: s.mentions })),
  });
}

// Cantons cannot be measured on the same footing and must not be averaged in.
// Their two-letter abbreviations are excluded because they collide with legal
// forms and ordinary words, and most canton names are too short to give a
// distinctive word, so a canton is matched — when it is matched at all — on an
// unusual fragment like "Innerrhoden" that a report may simply never use.
// Their 13% is an artefact of the matcher, not a finding about cantons, and
// averaging it into the headline would drag a real number down with a fake one.
const CANTONS = 'cantons';
const catStats = [...byCategory.values()];
const comparable = catStats.filter((c) => c.category !== CANTONS);
const allRespondents = comparable.reduce((s, c) => s + c.respondents, 0);
const allDiscussed = comparable.reduce((s, c) => s + c.discussed, 0);
const cantonStats = catStats.find((c) => c.category === CANTONS) || null;
const categories = catStats
  .map((c) => ({ ...c, discussed_share: c.respondents ? +(c.discussed / c.respondents).toFixed(3) : null,
    mentions_per_respondent: c.respondents ? +(c.mentions / c.respondents).toFixed(2) : null }))
  .sort((a, b) => (b.discussed_share ?? 0) - (a.discussed_share ?? 0));

// Which bodies are discussed most often across consultations — a count of
// documents, not of mentions, so one very long report cannot dominate.
const bodyCounts = new Map();
for (const c of perConsultation) {
  for (const t of c.top) {
    if (!bodyCounts.has(t.name)) bodyCounts.set(t.name, { organisation: t.name, category: t.category, reports_in_top_eight: 0, total_mentions: 0 });
    const e = bodyCounts.get(t.name);
    e.reports_in_top_eight++; e.total_mentions += t.mentions;
  }
}
const mostDiscussed = [...bodyCounts.values()].sort((a, b) => b.reports_in_top_eight - a.reports_in_top_eight).slice(0, 40);

const doc = {
  schema: 'evidence-layer/engagement@1',
  generated_at: new Date().toISOString(),
  question: 'Of those who submit a position, whose position does the administration actually argue with?',
  why_it_matters: 'An entitlement to be consulted is not the same as being heard, and being heard is not the same as being answered. The Ergebnisbericht lists everyone who wrote in and then discusses a fraction of them. That fraction is where the consultation phase does its work.',
  method: 'For each result report, the list of submissions is located and excluded, and the remaining text is searched for ONE identifier per respondent — its abbreviation where the list gives a usable one, otherwise the most distinctive word of its name, excluding common policy nouns. A respondent is "discussed" if it appears at least once outside the list.',
  coverage: {
    reports_measured: processed,
    reports_without_a_cached_pdf: skippedNoPdf,
    reports_without_a_usable_list_or_body: skippedNoList,
    respondent_slots_measured: catStats.reduce((s, c) => s + c.respondents, 0),
    comparable_respondent_slots: allRespondents,
    discussed_in_the_body: allDiscussed,
    share_discussed: allRespondents ? +(allDiscussed / allRespondents).toFixed(3) : null,
    share_appearing_only_in_the_list: allRespondents ? +(1 - allDiscussed / allRespondents).toFixed(3) : null,
    cantons_excluded_from_the_headline: cantonStats ? { respondents: cantonStats.respondents, reason: 'Two-letter abbreviations collide with legal forms and ordinary words, and most canton names carry no distinctive word, so cantons are systematically under-matched. Their rate is published in the category table and marked, but never averaged into the headline.' } : null,
  },
  findings: {
    by_category: categories.map((c) => (c.category === CANTONS ? { ...c, NOT_COMPARABLE: 'Systematically under-matched; see coverage.cantons_excluded_from_the_headline.' } : c)),
    most_frequently_discussed: mostDiscussed,
    per_consultation: perConsultation.sort((a, b) => String(b.start).localeCompare(String(a.start))).slice(0, 120),
  },
  caveats: [
    'Mentions measure attention, not agreement. A body whose demand was rejected at length scores higher than one whose demand was accepted in a sentence, and the measure cannot tell the two apart. It answers "whose position had to be addressed", not "who got their way".',
    'Matching is by abbreviation and by the single most distinctive word of the organisation\'s name, so it OVER-counts where that word is also ordinary German (a body named after a common noun) and UNDER-counts where the report uses a short form the list does not give.',
    'Two-letter cantonal abbreviations are excluded because they collide with legal forms and ordinary words; cantons are therefore matched on their name alone and their figures are the least reliable in the table.',
    'The list block is bounded heuristically. If a report\'s list runs long and the bound cuts early, part of the list is counted as body text and inflates every respondent in it.',
    'Only reports with a cached German PDF and a parseable list are measured, which is a fraction of all consultations and not a random one.',
    'Nothing here says the administration was wrong to discuss one body more than another. A submission that raises a legal problem needs answering; one that says "we agree" does not.',
  ],
  sources: {
    reports: 'https://fedlex.data.admin.ch (Ergebnisberichte)',
    respondent_lists: 'public/data/respondents.json',
  },
};
writeFileSync('public/data/engagement.json', JSON.stringify(doc, null, 1));
console.log(`engagement: ${processed} reports measured (${skippedNoPdf} no pdf, ${skippedNoList} no usable list/body)`);
console.log(`${allDiscussed} of ${allRespondents} comparable respondent slots discussed outside the list (${(100 * allDiscussed / (allRespondents || 1)).toFixed(1)}%) — cantons excluded, see coverage`);
console.log('by category:');
for (const c of categories) console.log(`  ${String(c.category).padEnd(22)} ${String(c.respondents).padStart(5)} respondents · ${(100 * c.discussed_share).toFixed(1)}% discussed · ${c.mentions_per_respondent} mentions each`);
