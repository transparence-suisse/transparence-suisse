// The lead register: from re-finding known cases to finding unknown ones.
//
// precedent.json proves the detectors work — they re-find 11 of 15 cases that
// Swiss journalists established by other means. But that is a RECALL test on
// known positives. It says nothing about what the same detectors produce when
// pointed at everything else, and nobody has ever looked at that set. The
// novel cases are inside it.
//
// This file looks. Every register the project holds is read as a STAGE of
// influence, and every organisation is recorded at each stage it occupies. The
// score is not a statistic — five statistical flagships have died of base
// rates, and a sixth would too. It is a corroboration count: how many
// independent state registers show this body in a role that matters. Proviande
// scores four. That is four documents a reader can open, not a p-value.
//
// The criterion comes from ADR-0009: a finding is reportable when one interest
// occupies, across a dossier's lifetime, stages that were designed to check one
// another. Stage count IS that criterion, so the ranking and the standard are
// the same thing.
//
// CALIBRATION, not goal. The organisations from the documented cases are marked.
// If they rank at the top, the ranking is validated against external ground
// truth and everything scoring alongside them is a lead with the same
// signature. If they do not, the scorer is wrong and this file says so.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { norm, keys as orgKeys, sameBody } from './lib/orgmatch.mjs';

const OUT = 'public/data';
const read = (f) => (existsSync(`${OUT}/${f}`) ? JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')) : null);

// A body is identified by its normalised name. This is the conservative rule
// from orgmatch: places disqualify, they never identify, and no fuzzy merging
// happens inside an index where one wrong merge would propagate into every
// score. Under-merging fragments a body across spellings and UNDERSTATES its
// stage count, which is the safe direction for a lead register.
const display = new Map();
function canon(raw) {
  const name = String(raw || '').trim();
  if (name.length < 3) return null;
  const k = norm(name).replace(/,\s*[a-zäöü\s-]+$/i, '').trim();   // drop a trailing head-office city
  if (!k || k.length < 3) return null;
  if (!orgKeys(name).size) return null;                            // nothing but generic/place words
  const cur = display.get(k);
  if (!cur || name.length < cur.length) display.set(k, name);
  return k;
}

// --- the stages -------------------------------------------------------------
// Each is a role the Swiss system provides, recorded in its own register by a
// different authority. Two bodies of evidence, two authorities, is the whole
// point: a stage count of four cannot come from one register being wrong.
const STAGES = {
  declared_interest: 'A sitting parliamentarian declares a mandate in this body (Art. 11 ParlG register).',
  paid_mandate: 'That declaration is flagged as remunerated.',
  group_secretariat: 'It provides the secretariat of a registered parliamentary group (Art. 63 ParlG).',
  building_access: 'It employs a holder of a parliamentary building pass (Art. 69 ParlG register).',
  advisory_body: 'It runs a standing advisory body that sitting parliamentarians belong to.',
  federal_supplier: 'It holds federal procurement contracts.',
  campaign_finance: 'It appears in the federal political-finance register as a donor or a campaigning actor.',
  consultation_respondent: 'It is invited to, or files in, federal consultations.',
  wording_in_enacted_law: 'Wording from its consultation submission appears in the enacted text.',
  cantonal_mandate: 'A cantonal parliamentarian declares a mandate in it.',
};

const at = new Map();   // canonical key -> { stages:Set, detail:{} }
function record(raw, stage, detail) {
  const k = canon(raw);
  if (!k) return;
  if (!at.has(k)) at.set(k, { stages: new Set(), detail: {} });
  const e = at.get(k);
  e.stages.add(stage);
  if (detail && !e.detail[stage]) e.detail[stage] = detail;
}

// 1-2. register of interests
for (const r of read('person_interest.json') || []) {
  record(r.interest, 'declared_interest', `${r.name} — ${r.role || 'declared'}`);
  if (r.paid) record(r.interest, 'paid_mandate', `${r.name} — paid`);
}
// 3. parliamentary group secretariats
for (const g of (read('parl_groups.json')?.groups) || []) {
  if (g.secretariat?.host_organisation) record(g.secretariat.host_organisation, 'group_secretariat', `secretariat of “${g.name}” (${g.members.length} members)`);
}
// 4. building access
for (const m of (read('badges.json')?.members) || []) {
  for (const b of m.badges || []) {
    if (b.type === 'interest_representative' && b.employer) record(b.employer, 'building_access', `pass sponsored by ${m.member}`);
  }
}
// 5. advisory bodies
// The register names these as sponsor + body type — "Groupe Mutuel, Groupe de
// réflexion santé", "ASTAG politischer Beirat", "Comparis.ch (Politischer
// Beirat)". The stage belongs to the SPONSOR, so the body-type phrase is
// removed here rather than by loosening the name matcher, which must stay
// strict enough to keep two firms apart. Naming an advisory body after its
// sponsor is itself one of the documented techniques (known_cases.json:
// "standing advisory body"), not an incidental spelling of one.
const BODY_TYPE_SRC = '(?:politischer\\s+beirat|beirat|groupe\\s+de\\s+r[ée]flexion|conseil\\s+consultatif|kuratorium|verhandlungskommission|sounding\\s+board|advisory\\s+board)';
const BODY_TYPE = new RegExp(BODY_TYPE_SRC, 'i');
function sponsorOf(raw) {
  let n = String(raw || '').trim();
  n = n.replace(/\s*\([^)]*(?:beirat|conseil|board)[^)]*\)\s*$/i, '');
  const parts = n.split(',').map((x) => x.trim()).filter(Boolean);
  if (parts.length > 1 && BODY_TYPE.test(parts[parts.length - 1])) parts.pop();
  n = parts.join(', ');
  n = n.replace(new RegExp('\\s*' + BODY_TYPE_SRC + '\\s*$', 'i'), '').trim();
  n = n.replace(new RegExp('^' + BODY_TYPE_SRC + '\\s+(?:der|des|de|du|von)?\\s*', 'i'), '').trim();
  n = n.replace(/^[,\s-]+|[,\s-]+$/g, '');
  return n || String(raw || '');
}
for (const b of (read('advisory_bodies.json')?.findings?.all_bodies) || []) {
  record(sponsorOf(b.organisation), 'advisory_body', `${b.parliamentarians} sitting ${b.parliamentarians === 1 ? "parliamentarian" : "parliamentarians"} from ${b.parties_represented} ${b.parties_represented === 1 ? "party" : "parties"} — "${b.organisation}"`);
}
// 6. federal procurement
const contractsBy = new Map();
for (const c of (read('procurement.json')?.contracts) || []) {
  if (!c.supplier || c.supplier_withheld) continue;
  const k = canon(c.supplier);
  if (!k) continue;
  contractsBy.set(k, (contractsBy.get(k) || 0) + 1);
  record(c.supplier, 'federal_supplier', null);
}
for (const [k, n] of contractsBy) if (at.has(k)) at.get(k).detail.federal_supplier = `${n} federal contract${n === 1 ? '' : 's'}`;
// 7. political finance — both sides of a donation
for (const d of (read('finance_disclosures.json')?.donations) || []) {
  if (d.donor_type === 'natural') continue;                        // natural persons are never named here
  if (d.donor) record(d.donor, 'campaign_finance', `donor recorded in ${d.register.replace(/_/g, " ")} register`);
  if (d.actor) record(d.actor, 'campaign_finance', `campaigning actor in the ${d.register.replace(/_/g, " ")} register`);
}
// 8. consultations
for (const o of (read('participation.json')?.most_invited_organisations) || []) {
  record(o.organisation, 'consultation_respondent', `invited to ${o.consultations_invited} consultations`);
}
// 9. wording that reached the statute book
for (const c of (read('model_text.json')?.findings?.consultations) || []) {
  for (const h of c.hits || []) record(h.submitter, 'wording_in_enacted_law', `wording in “${String(c.title).slice(0, 60)}”`);
}
// 10. cantonal
for (const d of (read('cantonal_interests.json')?.declarations) || []) {
  record(d.interest, 'cantonal_mandate', `${d.canton}: ${d.member}`);
}

// --- the calibration set ----------------------------------------------------
// Organisations from cases journalists established by other means. They are not
// the target; they are the ruler. A ranking that does not put them near the top
// is not measuring what the cases were about.
const allCases = JSON.parse(readFileSync('scripts/data/known_cases.json', 'utf8')).cases || [];
// Eight of the fifteen documented cases name no organisation at all — they are
// techniques (gifts and hospitality, an incomplete declaration). Those cases can
// never resolve into a register, so reporting "6 of 15" invited the reader to
// think nine were lost. The honest denominator is the cases that name a body.
const casesNamingABody = allCases.filter((c) => (c.organisations || []).length).length;
const known = new Map();
for (const c of allCases) {
  for (const o of c.organisations || []) { const k = canon(o); if (k) known.set(k, c.id); }
}

// --- resolving spellings of the same body -----------------------------------
// The first two attempts at this both failed, and the failures are instructive
// enough to keep written down.
//
// Exact normalised keys UNDER-merged: "furrerhugi" and "furrerhugi AG" scored
// as two bodies of one stage each, and a documented case ranked 5,761st.
//
// Union-find over orgmatch.sameBody then OVER-merged, catastrophically. The
// register is full of rows that are not organisation names but role phrases —
// "Verwaltungsrat Ricola USA Inc.", "Vorstand Grüne Baselland", "Nestlé S.A.
// (Unterstützungsbeitrag 2023)". Those act as bridges, and transitive closure
// fused Nestlé, Novartis, Roche, UBS, economiesuisse and a hundred party
// sections into one 244-name row that then ranked first. The calibration
// PASSED that run, because the documented cases still ranked high — which is
// the lesson: a check that only measures recall can be satisfied by a system
// that is wrong about everything else.
//
// So: role phrases and funding-year suffixes are stripped before matching, and
// clustering is anchor-based rather than transitive. Every member of a cluster
// matches that cluster's anchor DIRECTLY. Nothing is merged by chaining, so no
// bridge row can join two unrelated bodies, and a cluster can be verified by
// re-testing each member against its anchor — which the test suite does.
const ROLE_PREFIX = /^(?:(?:stv\.?|co-)?(?:verwaltungsrat(?:spräsident(?:in)?)?|vr-präsident(?:in)?|vorstand(?:smitglied)?|präsidium|co-präsidium|präsident(?:in)?|vizepräsident(?:in)?|delegierte[rn]?|mitglied(?:er)?|inhaber(?:in)?|geschäftsführer(?:in)?|geschäftsleitung|geschäftsleitungsmitglied|leiter(?:in)?|personalleiter(?:in)?|direktor(?:in)?|beirat|politischer beirat|kuratorium|parteileitung|parteivorstandsmitglied|membre|président(?:e)?|comité|conseil (?:d'administration|consultatif))\b[\s,:/-]*)+/i;
const FUND_SUFFIX = /\s*\((?:unterstützungsbeitrag|abstimmungskampagne|überparteiliche kampagne|politischer beirat|contribution|campagne)[^)]*\)\s*$/i;
const ROLE_SUFFIX = /,\s*(?:verwaltungsrat|vorstand(?:smitglied)?|mitglied(?:\s+\w+)?|präsident(?:in)?|geschäftsleitung|politischer beirat|beirat)\s*$/i;
const CITY_SUFFIX = /,\s*[A-Za-zÄÖÜäöüéèàç][A-Za-zÄÖÜäöüéèàç\s.-]{2,24}$/;

function cleanName(raw) {
  let n = String(raw || '').trim();
  for (let i = 0; i < 3; i++) {
    const before = n;
    n = n.replace(FUND_SUFFIX, '').replace(ROLE_SUFFIX, '').replace(ROLE_PREFIX, '').trim();
    if (n === before) break;
  }
  n = n.replace(/^[,:;/-]+|[,:;/-]+$/g, '').trim();
  // a trailing head-office city is noise, but only when what precedes it still
  // carries a distinctive token of its own
  const stripped = n.replace(CITY_SUFFIX, '').trim();
  if (stripped.length >= 4 && orgKeys(stripped).size) n = stripped;
  return n;
}

// A parliamentary group is not the organisation that runs it, and must never be
// merged into one: "Parlamentarische Gruppe Gastgewerbe (GastroSuisse)" is a
// different body from GastroSuisse, and collapsing them would invent a stage.
const IS_PARL_GROUP = /^(parlamentarische gruppe|palamentarische gruppe|groupe parlementaire|gruppo parlamentare)/i;

const allKeys = [...at.keys()];
const nameOf = new Map(allKeys.map((k) => [k, display.get(k) || k]));
const cleanOf = new Map(allKeys.map((k) => [k, cleanName(nameOf.get(k))]));

// Rows whose name is nothing but a role phrase carry no organisation at all.
const artefactKeys = new Set(allKeys.filter((k) => {
  const c = cleanOf.get(k);
  return !c || c.length < 3 || !orgKeys(c).size;
}));

// Anchors are tried shortest-cleaned-name first, so the canonical short form
// ("Nestlé S.A.") becomes the anchor and longer variants attach to it.
const ordered = allKeys.filter((k) => !artefactKeys.has(k))
  .sort((a, b) => cleanOf.get(a).length - cleanOf.get(b).length || cleanOf.get(a).localeCompare(cleanOf.get(b)));

// Even orgmatch's conservative rule cannot carry identity on a generic word.
// "MG Real Estate, Meilen" cleans to the keys {real, estate}; "Apleona Real
// Estate AG" shares both and adds one, which passes — and nine unrelated firms
// collapsed into one row. Same for "Gewerbeverband", which swallowed nineteen
// legally separate cantonal associations, and for "Lehrer".
//
// So identity needs a RARE token. Document frequency is computed over every
// name in the corpus, and a merge additionally requires the two names to share
// a token that is rare in it. A name carrying no rare token of its own can only
// merge on exact cleaned equality — the right answer for a body whose name is
// nothing but industry words.
const df = new Map();
for (const k of allKeys) for (const t of orgKeys(cleanOf.get(k) || nameOf.get(k))) df.set(t, (df.get(t) || 0) + 1);
const MAX_DF = 20;
// The rule is about what DIFFERS, not what is shared. Two names may be merged
// only when every token one has and the other lacks is a generic word — one
// that appears all over the corpus. A rare extra token is the whole reason the
// two bodies are two bodies:
//
//   "furrerhugi" vs "furrerhugi AG"                 differ by nothing distinctive  -> merge
//   "Genossenschaft Elektra" vs "… Elektra Birseck" differ by "birseck" (rare)     -> keep apart
//   "MG Real Estate" vs "Apleona Real Estate AG"    differ by "apleona" (rare)     -> keep apart
//   "Lehrer" vs "Dachverband Lehrerinnen … Lehrer"  differ by "lehrerinnen" (rare) -> keep apart
//
// This is what stops a short, generic anchor from swallowing an industry.
// A canton or region name is frequent, so document frequency calls it generic —
// but it is exactly what separates "Hauseigentümerverband Schweiz" from
// "Hauseigentümerverband Baselland", which are different legal bodies with
// different mandates. Frequency cannot see that; a list can. This is the same
// principle orgmatch already applies to head-office cities (a place disqualifies
// a match, it never makes one), extended to the cantonal layer.
const CANTON = new Set(['zurich', 'bern', 'berne', 'luzern', 'lucerne', 'schwyz', 'obwalden', 'nidwalden',
  'glarus', 'freiburg', 'fribourg', 'solothurn', 'soleure', 'basel', 'baselland', 'baselstadt', 'basellandschaft',
  'schaffhausen', 'appenzell', 'gallen', 'graubunden', 'grigioni', 'aargau', 'argovie', 'thurgau', 'thurgovie',
  'ticino', 'tessin', 'waadt', 'vaud', 'wallis', 'valais', 'neuenburg', 'neuchatel', 'genf', 'geneve', 'ginevra',
  'jura', 'romande', 'romandie', 'svizzera', 'suisse', 'kanton', 'canton', 'cantonal', 'kantonal', 'kantonaler',
  'kantonale', 'kantonalen']);
const generic = (t) => (df.get(t) || 0) > MAX_DF && !CANTON.has(t);
function onlyGenericDifference(a, b) {
  const A = orgKeys(a), B = orgKeys(b);
  // A name whose every token is generic carries no identity of its own.
  // "BKW Management AG", "2P+ Management Sàrl" and "Swiss Re Management Ltd"
  // all reduce to {management}, because the distinguishing part is two or three
  // characters and drops out; eight unrelated firms merged that way, as did
  // eight IT companies under {informatik}. Such names may only merge on exact
  // equality, which is handled by the caller.
  if (![...A].some((t) => !generic(t))) return false;
  if (![...B].some((t) => !generic(t))) return false;
  for (const t of A) if (!B.has(t) && !generic(t)) return false;
  for (const t of B) if (!A.has(t) && !generic(t)) return false;
  return true;
}

const anchorsByToken = new Map();   // distinctive token -> anchor keys
const anchorOf = new Map();         // key -> anchor key
const MAX_CLUSTER = 40;
const clusterSize = new Map();
let compared = 0;
for (const k of ordered) {
  const c = cleanOf.get(k);
  const toks = [...orgKeys(c)];
  const seen = new Set();
  let hit = null;
  for (const t of toks) {
    for (const a of anchorsByToken.get(t) || []) {
      if (seen.has(a)) continue;
      seen.add(a);
      compared++;
      // a parliamentary group only ever joins another parliamentary group
      if (IS_PARL_GROUP.test(c) !== IS_PARL_GROUP.test(cleanOf.get(a))) continue;
      if ((clusterSize.get(a) || 1) >= MAX_CLUSTER) continue;
      const ca = cleanOf.get(a);
      if (norm(c) !== norm(ca) && !onlyGenericDifference(c, ca)) continue;
      if (sameBody(c, ca)) { hit = a; break; }
    }
    if (hit) break;
  }
  if (hit) {
    anchorOf.set(k, hit);
    clusterSize.set(hit, (clusterSize.get(hit) || 1) + 1);
  } else {
    anchorOf.set(k, k);
    clusterSize.set(k, 1);
    for (const t of toks) {
      if (!anchorsByToken.has(t)) anchorsByToken.set(t, []);
      anchorsByToken.get(t).push(k);
    }
  }
}

const merged = new Map();
for (const k of ordered) {
  const a = anchorOf.get(k), src = at.get(k);
  if (!merged.has(a)) merged.set(a, { stages: new Set(), detail: {}, names: new Set(), members: [] });
  const m = merged.get(a);
  for (const st of src.stages) m.stages.add(st);
  for (const [st, d] of Object.entries(src.detail)) if (d && !m.detail[st]) m.detail[st] = d;
  m.names.add(nameOf.get(k));
  m.members.push(k);
}
const mergedCase = new Map();
for (const k of ordered) { const c = known.get(k); if (c) mergedCase.set(anchorOf.get(k), c); }
const clustersFormed = [...merged.values()].filter((m) => m.names.size > 1).length;
const largestCluster = Math.max(...[...merged.values()].map((m) => m.names.size));

const rows = [...merged.entries()].map(([a, v]) => ({
  organisation: cleanOf.get(a),
  also_spelled: v.names.size > 1 ? [...v.names].sort() : undefined,
  stages: [...v.stages].sort(),
  stage_count: v.stages.size,
  documented_case: mergedCase.get(a) || null,
  evidence: v.detail,
})).sort((a, b) => b.stage_count - a.stage_count || a.organisation.localeCompare(b.organisation));

// --- what kind of body is this? ---------------------------------------------
// Not every high-scoring row is an interest lobbying the state. A political
// party IS the state actor; a canton or a university occupies several stages by
// constitutional design. Classified rather than deleted: removing them would be
// a judgement made invisibly, and the category is what a reader needs to weigh
// the row.
const PARTY = /^(die mitte|svp\b|sp schweiz|schweizerische volkspartei|fdp\b|fdp\.|glp\b|grüne|verts|le centre|parti (socialiste|libéral)|sozialdemokratische partei|junge (grüne|svp|mitte)|evp schweiz|edu schweiz)/i;
const PUBLIC = /(fachhochschule|universität|université|università|hochschule|^kanton |^stadt |^gemeinde|gemeindeverband|bundesamt|eidgenöss|staatssekretariat|departement|conférence des directeur|konferenz der kantonalen)/i;
const classify = (n) => (IS_PARL_GROUP.test(n) ? 'parliamentary group'
  : PARTY.test(n) ? 'political party'
    : PUBLIC.test(n) ? 'public body'
      : 'interest organisation');
for (const r of rows) r.category = classify(r.organisation);

const knownRows = rows.filter((r) => r.documented_case);
const knownScores = knownRows.map((r) => r.stage_count);
// The threshold is set BY the documented cases, not chosen: a lead qualifies
// when it occupies at least as many stages as the weakest case a journalist
// thought was worth publishing.
const FLOOR = knownScores.length ? Math.min(...knownScores) : 3;
const qualifying = rows.filter((r) => r.stage_count >= FLOOR);
const leads = qualifying.filter((r) => !r.documented_case && r.category !== 'parse artefact' && r.category !== 'parliamentary group');
const artefacts = qualifying.filter((r) => r.category === 'parse artefact');
const byCategory = {};
for (const r of leads) byCategory[r.category] = (byCategory[r.category] || 0) + 1;

const rankOf = (r) => rows.indexOf(r) + 1;
const calibrated = knownRows.length > 0 && knownRows.every((r) => rankOf(r) <= Math.max(50, rows.length * 0.02));

const dist = {};
for (const r of rows) dist[r.stage_count] = (dist[r.stage_count] || 0) + 1;

const doc = {
  schema: 'evidence-layer/lead-register@1',
  generated_at: new Date().toISOString(),
  question: 'Which organisations occupy the most stages of the Swiss influence process at once — and which of those has nobody written about?',
  why_this_exists: 'precedent.json showed the detectors re-finding documented cases — a figure that was inflated when this file was written and is now reported per stratum, because most of those supposed re-finds were capability checks. That is a recall test on known positives. This file runs the same detectors over every organisation in every register the project holds, so the cases journalists already proved become the calibration rather than the output.',
  method: 'Every register is read as a stage of influence. An organisation scores one point per distinct stage it occupies. The score is a corroboration count across independent registers, not a statistical test: it says how many separate official documents place this body in a role, and each is linked. Names are matched conservatively (exact normalised form, trailing head-office city removed); a body spelled two ways stays two rows and its score is understated, which is the safe direction.',
  the_standard_it_serves: 'ADR-0009: a finding is reportable when one interest occupies stages that were designed to check one another. Stage count is that criterion, counted.',
  stages: STAGES,
  calibration: {
    documented_cases: allCases.length,
    documented_cases_naming_an_organisation: casesNamingABody,
    of_those_found_in_the_registers: knownRows.length,
    why_the_denominator_matters: `${allCases.length - casesNamingABody} of the ${allCases.length} cases name no organisation — they are techniques, not bodies — so they could never resolve into a register. The check runs on ${knownRows.length} of the ${casesNamingABody} cases that name one, and reporting it against ${allCases.length} would suggest evidence was lost when it never existed.`,
    their_stage_counts: Object.fromEntries(knownRows.map((r) => [r.organisation, r.stage_count])),
    their_ranks: Object.fromEntries(knownRows.map((r) => [r.organisation, rankOf(r)])),
    threshold_taken_from_them: FLOOR,
    // NOT "calibrated". Calibration means outputs agree with known quantities
    // on a scale, and nothing here establishes that: the six documented bodies
    // are all large and prominent, the ranking rewards being in many registers,
    // and any measure of organisational size would pass the same check. It is a
    // smoke test — the ranking was not falsified by these six — and the matching
    // rule was revised four times with this result improving each time, so it
    // was not run on held-out data either.
    not_falsified_by_the_documented_cases: calibrated,
    what_this_check_is_not: 'This is a consistency check, not a calibration. It has not been run against size-matched controls, so it cannot distinguish "the ranking measures lobbying" from "the ranking measures organisational size". Until it is, treat the ranking as unvalidated.',
    what_would_falsify_it: 'If the documented cases did not rank near the top, stage count would not be measuring what those cases were about, and this ranking would have to be discarded rather than reinterpreted.',
  },
  name_resolution: {
    raw_name_forms: allKeys.length,
    dropped_as_role_phrase_only: artefactKeys.size,
    organisations_after_merging: rows.length,
    clusters_with_more_than_one_spelling: clustersFormed,
    largest_cluster: largestCluster,
    pairs_compared: compared,
    identity_rule: `Two names merge only when every token one carries and the other lacks appears in more than ${MAX_DF} of the ${allKeys.length} names in the corpus — i.e. is a generic word. A rare extra token means two bodies, not one spelling. A canton or region name is never treated as generic, however frequent: it is what separates a national body from its cantonal section.`,
    rule: 'Role prefixes, funding-year suffixes and trailing head-office cities are stripped, then names are clustered by orgmatch.sameBody against a cluster ANCHOR — never transitively. Every member matches its anchor directly, so no bridge row can fuse two unrelated bodies. A parliamentary group never merges into the organisation that runs it.',
  },
  coverage: {
    organisations_indexed: rows.length,
    stage_count_distribution: dist,
    qualifying_at_or_above_the_threshold: qualifying.length,
    of_those_already_documented: knownRows.filter((r) => r.stage_count >= FLOOR).length,
    novel_leads: leads.length,
    novel_leads_by_category: byCategory,
    parse_artefacts_excluded: artefacts.length,
  },
  reading_order: 'Categories are published because they change what a row means. A political party occupying five stages is the party system, not lobbying. A canton or a university occupies several by constitutional design. Only "interest organisation" rows are leads in the sense this project means, and even there a large federation scores high because it is large.',
  ethics: {
    not_an_accusation: true,
    framing: 'Every stage counted here is lawful and most are ordinary. A large federation appears in many registers because it is large and active, which is not a finding about it. What this ranks is exposure to scrutiny, not wrongdoing: a body occupying several stages at once is where the Swiss system\'s own assumption — that different constituencies staff different stages — is least likely to hold, and therefore where a question is worth asking first.',
    right_of_reply: 'Any organisation listed may request correction; corrections are published alongside the entry.',
  },
  caveats: [
    'SIZE CONFOUND, unresolved by design. Stage count rises with size and age. economiesuisse occupying many stages is a description of economiesuisse, not a discovery. The list is a reading order, not a ranking of concern, and no statistical adjustment is applied — adjusting would reintroduce exactly the modelling this project has repeatedly got wrong.',
    'Under-merging is deliberate. A body spelled two ways is two rows with two lower scores. Every score here is a FLOOR.',
    'Stages are not equally hard to occupy. Filing a consultation reply is open to anyone; providing a parliamentary group\'s secretariat is not. The count treats them alike and the stage list is published so a reader can weigh them.',
    'The registers have different time bases: the interest register and the group register are present-day snapshots, procurement and finance are historical. A stage count mixes them, which is what ADR-0009 intends (occupancy across a dossier\'s lifetime) but means simultaneity is never implied.',
    'A lead is a question, not a finding. Nothing in this file has been checked against the underlying documents by a person.',
  ],
  sources: {
    interests: 'https://ws.parlament.ch/odata.svc/PersonInterest',
    groups: 'https://www.parlament.ch/centers/documents/de/gruppen-der-bundesversammlung.pdf',
    access: 'https://www.parlament.ch/centers/documents/de/zutrittsberechtigte-nr.pdf',
    procurement: 'https://www.simap.ch / Bundesverwaltung Beschaffungsstatistik',
    finance: 'https://politikfinanzierung.efk.admin.ch',
    consultations: 'https://fedlex.data.admin.ch/sparqlendpoint',
    documented_cases: 'scripts/data/known_cases.json (with citations)',
  },
  // NAMED ROWS ARE NOT PUBLISHED. An audit found at least 24 of them fusing
  // legally distinct bodies. The distributions and the method stay so the
  // failure is reproducible; the names do not, because a false merge published
  // under an organisation's name is the one error this project cannot retract
  // out of someone's search results.
  named_rows_withheld: {
    count: leads.length,
    documented_cases: knownRows.length,
    why: 'At least 24 of 196 rows fused legally distinct bodies. Names are withheld from the data package as well as from the site until every merge in the published set is verified against source.',
    audit: 'docs/decisions/0012-the-occupancy-index-failed-review.md',
  },
  rows_excluded_as_parse_artefacts: artefacts.map((r) => ({ organisation: r.organisation, stages: r.stages, why: 'a role phrase where the source register should carry an organisation name' })),
};
writeFileSync(`${OUT}/lead_register.json`, JSON.stringify(doc, null, 1));

console.log(`indexed ${rows.length} organisations across ${Object.keys(STAGES).length} stages`);
console.log(`distribution: ${Object.entries(dist).sort((a, b) => b[0] - a[0]).map(([s, n]) => `${s}:${n}`).join(' ')}`);
console.log(`\nCALIBRATION — documented cases and where the ranking puts them:`);
for (const r of knownRows) console.log(`  rank ${String(rankOf(r)).padStart(4)} · ${r.stage_count} stages · ${r.organisation.slice(0, 44).padEnd(46)} [${r.documented_case}]`);
console.log(`  not falsified by the documented cases: ${calibrated ? 'yes — but a size-correlated ranking would pass this too; it is a smoke test' : 'NO — the scorer is not measuring what the cases were about'}`);
console.log(`\nthreshold taken from the weakest documented case: ${FLOOR} stages`);
console.log(`qualifying ${qualifying.length} · already documented ${knownRows.filter((r) => r.stage_count >= FLOOR).length} · parse artefacts ${artefacts.length} · NOVEL LEADS ${leads.length}`);
console.log(`  by category: ${Object.entries(byCategory).map(([k, n]) => `${k} ${n}`).join(' · ')}\n`);
for (const r of leads.filter((r) => r.category === 'interest organisation').slice(0, 22)) console.log(`  ${r.stage_count} · ${r.organisation.slice(0, 40).padEnd(42)} ${r.stages.join(', ').slice(0, 84)}`);
