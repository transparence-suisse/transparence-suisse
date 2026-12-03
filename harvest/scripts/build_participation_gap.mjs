// Invited versus heard: the participation gap.
//
// Two lists exist for the same consultation. The Adressatenliste records who
// the state invited, in statutory categories fixed by VlG Art. 4 Abs. 3. The
// Ergebnisbericht records who actually submitted a position. The difference
// between them is the part that matters: an entitlement to be consulted is not
// the same as being heard, and whichever actors convert invitations into
// submissions most reliably are the ones shaping the text.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';

const inv = JSON.parse(readFileSync('public/data/participation.json', 'utf8'));
const res = JSON.parse(readFileSync('public/data/respondents.json', 'utf8'));

const invited = new Map(inv.per_consultation.map((c) => [c.consultation, c]));
const responded = new Map(res.per_consultation.map((c) => [c.consultation, c]));
const shared = [...invited.keys()].filter((k) => responded.has(k));

// statutory categories differ in naming between the two sources; map to common ones
const INV_CAT = { 1: 'cantons', 2: 'parties', 3: 'municipal', 4: 'economy', 5: 'other' };
const pairs = shared.map((uri) => {
  const i = invited.get(uri), r = responded.get(uri);
  const inByCat = {}, reByCat = {};
  for (const [c, n] of Object.entries(i.by_category)) inByCat[INV_CAT[c] || c] = n;
  for (const [c, n] of Object.entries(r.by_category)) reByCat[c] = n;
  return {
    consultation: uri, start: i.start,
    invited_total: i.organisations, responded_total: r.respondents,
    response_rate: i.organisations ? +(r.respondents / i.organisations).toFixed(3) : null,
    invited_by_category: inByCat, responded_by_category: reByCat,
  };
}).sort((a, b) => String(b.start).localeCompare(String(a.start)));

// --- organisation-level matching -----------------------------------------
// The right unit. Category labels differ between the two documents and cannot
// be aligned, so conversion is computed per BODY: of the organisations invited
// to a given consultation, which of them appear in that consultation's list of
// submissions? Names are normalised and matched on their distinctive tokens.
const norm = (x) => (x || '').toLowerCase()
  .replace(/[äàâ]/g, 'a').replace(/[öô]/g, 'o').replace(/[üû]/g, 'u').replace(/[éèê]/g, 'e')
  .replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
const GENERIC = new Set(['der','die','das','und','von','fur','schweiz','schweizer','schweizerische','schweizerischer','suisse','svizzera','de','des','du','la','le','les','association','verband','verein','vereinigung','stiftung','federation','swiss','union','groupe','gruppe','dachverband','fachverband','organisation','konferenz','conference','kanton','canton','staatskanzlei','regierungsrat']);
const keyset = (name) => new Set(norm(name).split(' ').filter((w) => w.length >= 4 && !GENERIC.has(w)));
function sameBody(a, b) {
  if (norm(a) === norm(b)) return true;
  const A = keyset(a), B = keyset(b);
  if (!A.size || !B.size) return false;
  const shared = [...A].filter((w) => B.has(w));
  const strong = shared.filter((w) => w.length >= 6);
  return strong.length >= 1 || shared.length >= 2;
}

const orgStats = new Map();   // organisation -> {invited, responded}
let invitedTotal = 0, matchedTotal = 0;
for (const uri of shared) {
  const inv0 = invited.get(uri).names || [];
  const res0 = (responded.get(uri).names || []).map((r) => r.name);
  for (const o of inv0) {
    invitedTotal++;
    const hit = res0.some((r) => sameBody(o.name, r));
    if (hit) matchedTotal++;
    const k = o.name;
    if (!orgStats.has(k)) orgStats.set(k, { organisation: k, category: o.category, invited: 0, responded: 0 });
    const e = orgStats.get(k);
    e.invited++; if (hit) e.responded++;
  }
}
const perOrganisation = [...orgStats.values()]
  .filter((o) => o.invited >= 5)
  .map((o) => ({ ...o, response_rate: +(o.responded / o.invited).toFixed(3) }))
  .sort((a, b) => b.response_rate - a.response_rate || b.invited - a.invited);

const CAT_LABEL = { 1: 'cantons', 2: 'parties', 3: 'municipal umbrella bodies', 4: 'national economic umbrella bodies', 5: 'other interested circles (discretionary)' };
const byInvitedCategory = {};
for (const o of orgStats.values()) {
  const c = CAT_LABEL[o.category] || 'unclassified';
  (byInvitedCategory[c] ??= { category: c, invited: 0, responded: 0 });
  byInvitedCategory[c].invited += o.invited;
  byInvitedCategory[c].responded += o.responded;
}
const categoryConversion = Object.values(byInvitedCategory)
  .map((c) => ({ ...c, response_rate: c.invited ? +(c.responded / c.invited).toFixed(3) : null }))
  .sort((a, b) => (b.response_rate ?? 0) - (a.response_rate ?? 0));

// aggregate conversion per statutory category
const CATS = ['cantons', 'parties', 'municipal', 'economy', 'other'];
const agg = CATS.map((c) => {
  const invN = pairs.reduce((s, p) => s + (p.invited_by_category[c] || 0), 0);
  const resN = pairs.reduce((s, p) => s + (p.responded_by_category[c] || 0), 0);
  return { category: c, invited: invN, responded: resN, conversion: invN ? +(resN / invN).toFixed(3) : null };
}).sort((a, b) => (b.conversion ?? 0) - (a.conversion ?? 0));

const doc = {
  schema: 'evidence-layer/participation-gap@1',
  generated_at: new Date().toISOString(),
  question: 'Of those invited into a consultation, who actually submits a position?',
  reproducibility: 'Recomputable from public/data/participation.json (addressee lists) and public/data/respondents.json (Ergebnisberichte).',
  coverage: {
    consultations_with_an_addressee_list: invited.size,
    consultations_with_a_respondent_list: responded.size,
    consultations_with_both: shared.length,
  },
  caveats: [
    'Only consultations publishing BOTH an addressee list and an Ergebnisbericht can be compared. That is 265 of the 506 with an addressee list — a little over half, and not a random half: publishing a result report at all is a choice made per dossier, so the comparable set may be the better-documented end of the distribution.',
    'Category labels come from two different documents and are aligned by name. The alignment is POOR: the Ergebnisbericht heading for economic umbrella bodies rarely matches, so those respondents are counted under "other". Per-category conversion rates are therefore not interpretable and are published only for transparency about what the current extraction does.',
    'Respondents include bodies that were never formally invited (anyone may submit), so a conversion rate can exceed 1.',
    'A submission may be a single sentence or a fifty-page brief; counting them equally measures presence, not weight.',
    'Name matching between the two documents UNDER-detects: a body invited under its full legal name and listed among respondents under an abbreviation or its French form will not match. Every rate here is therefore a FLOOR, and the true conversion is somewhat higher.',
    'A low rate is not apathy. Most bodies are invited to every consultation regardless of subject, so a transport association ignoring a tax consultation is the system working, not a failure.',
    'Rates are driven largely by whether an invitation was TARGETED. Universities, invited selectively on relevant dossiers, answer 85-91% of the time; bodies on the standing list, invited to everything, answer far less often. The category figures should be read as a property of how the invitation list is built, not as a measure of any body\'s engagement.',
  ],
  method_note: 'Conversion is computed per ORGANISATION: for each consultation, which of the invited bodies appear in that consultation\'s list of submissions. An earlier version compared category totals across the two documents, which is invalid — they label categories differently and the Ergebnisbericht heading for economic bodies rarely matches. The category breakdown below now uses the INVITATION document\'s statutory category for both sides, so it is internally consistent.',
  organisation_level: {
    invited_slots: invitedTotal,
    matched_to_a_submission: matchedTotal,
    overall_response_rate: invitedTotal ? +(matchedTotal / invitedTotal).toFixed(3) : null,
  },
  response_rate_by_statutory_category: categoryConversion,
  most_responsive_organisations: perOrganisation.slice(0, 40),
  least_responsive_organisations: perOrganisation.filter((o) => o.invited >= 20).slice(-20).reverse(),
  conversion_by_statutory_category: agg,
  per_consultation: pairs,
};
writeFileSync('public/data/participation_gap.json', JSON.stringify(doc, null, 1));
console.log(`consultations with an addressee list: ${invited.size} · with a respondent list: ${responded.size} · with BOTH: ${shared.length}`);
if (shared.length) {
  const rates = pairs.map((p) => p.response_rate).filter((x) => x != null).sort((a, b) => a - b);
  console.log(`response rate — median ${rates[Math.floor(rates.length / 2)]} · min ${rates[0]} · max ${rates.at(-1)}`);
  console.log(`organisation-level: ${matchedTotal} of ${invitedTotal} invitations converted to a submission (${(100 * matchedTotal / invitedTotal).toFixed(1)}%)`);
  console.log('response rate by statutory category (invitation document\'s own categories):');
  for (const c of categoryConversion) console.log(`  ${c.category.padEnd(44)} ${String(c.responded).padStart(5)}/${String(c.invited).padEnd(6)} = ${c.response_rate}`);
  console.log('most responsive organisations (invited 5+ times):');
  for (const o of perOrganisation.slice(0, 12)) console.log(`  ${String(o.response_rate).padStart(5)}  ${String(o.responded)}/${o.invited}  ${o.organisation.slice(0, 52)}`);
}
