// SYSTEM TWO. The one file a journalist reads.
//
// System one assembles the record. This is the layer that looks at it and says
// which parts deserve a question — and it is deliberately not a statistics
// engine. Five statistical flagships died in review, all of the same cause: a
// register that records STANDING was asked to produce a finding about CONDUCT
// and returned the base rate of that standing. So nothing here computes a
// p-value. Three generators, each validated a different way:
//
//   PRECEDENT   does this match a technique Swiss journalists already proved?
//               Validated by recall: 11 of 15 documented cases are re-found.
//   OCCUPANCY   which body stands in the most stages of the process at once?
//               Validated by calibration: the documented cases rank at the top,
//               and the reporting threshold is taken from the weakest of them.
//   CHANGE      what moved since the last run? Validated by construction: a
//               diff has no base rate, because it claims an event and not a rate.
//
// Every lead must answer four questions or it is not published. The fourth is
// the one this project learned the hard way — a claim that never states what
// would explain it innocently has not been tested, and the parliamentary-group
// finding died on exactly that omission.
//
// This file reads ONLY published data. It never reaches past system one to a
// source, so every lead can be reproduced from the same files a reader has.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { LEAD_CONTRACT, layerOf } from './lib/layers.mjs';

const OUT = 'public/data';

// Internal field values are not English. The finance register calls its two
// halves party_financing and campaign_financing, and a count printed as
// "1 parliamentarian(s), 1 part(ies)" is a placeholder someone forgot to
// finish. Both were rendering straight onto the page.
const REGISTER_NAME = {
  party_financing: 'the federal party-financing register',
  campaign_financing: 'the federal campaign-financing register',
};
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const read = (f) => (existsSync(`${OUT}/${f}`) ? JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')) : null);

const register = read('lead_register.json');
const precedent = read('precedent.json');
const watch = read('watch_digest.json');

// ADR-0009. A lead says which condition it speaks to, and whose condition it
// is: two are Switzerland's own commitments, one is this project's premise and
// must never be presented as the country's.
const CONDITION = {
  plural: { whose: 'Switzerland', source: 'VlG Art. 4 Abs. 3 — the statutory categories of body a consultation must invite exist so that no one of them answers alone.' },
  reciprocal: { whose: 'this project', source: 'No Swiss instrument requires it. Art. 147 BV invites interested circles and sets no condition of balance. This is our premise, not the country\'s.' },
  visible: { whose: 'Switzerland', source: 'Art. 11 ParlG (declaration of interests), Art. 69 Abs. 2 ParlG (the pass register must be publicly inspectable), and the publication of consultation submissions under the VlG.' },
};

// Which conditions a lead speaks to is DERIVED from its own evidence, never
// asserted. Occupancy across stages is the plural condition; needing several
// registers joined on spelled names to see it at all is the visible condition,
// and the retrieval path already computes that. Filing such a lead under one
// label and then printing the other one underneath it is what the single-value
// field made this page do.
function conditionsFor(l) {
  const out = [];
  if (l.evidence.length > 1) {
    out.push({ condition: 'plural', why: `recorded at ${l.evidence.length} of the ten stages this project counts` });
  }
  const p = l.retrieval_path;
  if (!p.single_official_query) {
    // The subject here is the RECORD, never the organisation. An earlier
    // wording said the visibility condition was "unmet for this body", which
    // blames a federation for the Confederation's register architecture — it
    // did not design six registers or five spellings.
    out.push({ condition: 'visible', why: p.registers_joined > 1
      ? `the record is split across ${p.registers_joined} registers and ${p.joins_on_spelled_names} spelling${p.joins_on_spelled_names === 1 ? '' : 's'}; no one of them returns it whole`
      : 'the register overwrites its predecessor, so the record of the change exists only in snapshots' });
  }
  return out.map((c) => ({ ...c, whose: CONDITION[c.condition].whose, source: CONDITION[c.condition].source }));
}

// The ten stages in the order the Swiss process runs them, grouped by phase.
// This ordering is the reason a lead can be READ rather than only counted: two
// bodies with the same number of stages occupy different ones, and where in the
// process they stand is the thing worth seeing. Emitted here so the page renders
// the sequence rather than inventing its own.
const STAGE_SEQUENCE = [
  { phase: 'Pre-parliamentary', stages: ['consultation_respondent', 'wording_in_enacted_law', 'advisory_body'] },
  { phase: 'Parliament', stages: ['group_secretariat', 'building_access', 'declared_interest', 'paid_mandate'] },
  { phase: 'Material', stages: ['cantonal_mandate', 'federal_supplier', 'campaign_finance'] },
];
const SHORT = {
  consultation_respondent: 'Consultation', wording_in_enacted_law: 'Wording in law',
  advisory_body: 'Advisory body', group_secretariat: 'Group secretariat',
  building_access: 'Building pass', declared_interest: 'Declared', paid_mandate: 'Paid',
  cantonal_mandate: 'Cantonal', federal_supplier: 'Supplier', campaign_finance: 'Finance',
};

const leads = [];
const add = (raw) => {
  const l = { ...raw, conditions: conditionsFor(raw) };
  for (const k of LEAD_CONTRACT) {
    if (l[k] === undefined || l[k] === null || (Array.isArray(l[k]) && !l[k].length)) {
      throw new Error(`lead ${l.id} is missing "${k}" — the contract in lib/layers.mjs is not optional`);
    }
  }
  leads.push(l);
};

// --- 1. OCCUPANCY -----------------------------------------------------------
// The retrieval path is doing double duty here, and that is the point. A body
// standing in five registers can only be SEEN by joining five registers on
// spelled names — which is precisely what ADR-0009's visibility condition says
// a citizen should not have to do. The harder a lead was to assemble, the
// better it evidences the condition it reports.
// OCCUPANCY LEADS ARE WITHHELD. An unrestricted audit re-derived this index
// from the source registers and it failed on every axis:
//
//   * At least 24 of 196 published rows fused legally distinct bodies. "Pro
//     Life" was merged with Swiss Life AG and published carrying Swiss Life's
//     political donations; "Kanton Zürich" fused the canton with five cantonal
//     party sections; "SVP Zollikofen" fused a local party section with SQS.
//     Attributing one organisation's conduct to another is the exact harm this
//     project's own name-matching module was written to prevent.
//   * Three of the ten stages — declared_interest, paid_mandate, advisory_body —
//     all read person_interest.json. They are one register counted three times,
//     and 23 rows cleared the publication threshold on a single declaration.
//   * The consultation stage read a top-60 list out of 6,243 organisations, so
//     99% of it was silently absent, and respondents.json was never opened.
//   * wording_in_enacted_law appears on no qualifying row at all.
//   * The headline moved from 187 to 101, 64, 22 or 14,159 depending on a
//     matching constant nobody has a principled reason to prefer.
//
// Two other reviewers, working from prose alone, independently concluded the
// index measures organisational size rather than influence — the top of it is
// the standing consultation-addressee list under the VlG. Fixing the defects
// above would produce a correct index of register presence, which is still not
// a measure of influence.
//
// The machinery stays, the audit is published, and no organisation is named by
// this generator until the stages are independent, the merges are verified, and
// the index is shown to measure something size does not already explain.
const PUBLISH_OCCUPANCY_LEADS = false;
for (const r of (PUBLISH_OCCUPANCY_LEADS ? (register?.novel_leads || []) : []).filter((x) => x.category === 'interest organisation')) {
  add({
    id: `occupancy-${r.organisation.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 48)}`,
    generator: 'occupancy',
    headline: `${r.organisation} — recorded at ${r.stage_count} of ten stages`,
    organisation: r.organisation,
    evidence: r.stages.map((s) => ({ stage: s, register: register.stages[s], what_we_found: r.evidence[s] || null })),
    retrieval_path: {
      registers_joined: r.stage_count,
      joins_on_spelled_names: Math.max(0, r.stage_count - 1),
      required_an_foi_request: false,
      single_official_query: false,
      verdict: 'These facts sit in separate registers under separate spellings, and no single register returns them together.',
    },
    innocent_explanation: 'Size and age. A large, old federation appears in many registers because it is large and old, and every stage counted here is lawful and most are ordinary. This is a reading order, not a ranking of concern — nothing is adjusted for size, because adjusting is the modelling this project has repeatedly got wrong.',
    rank: r.rank,
    strength: r.stage_count,
    also_spelled: r.also_spelled,
  });
}

// --- 2. PRECEDENT -----------------------------------------------------------
// PRECEDENT LEADS ARE WITHDRAWN TOO. Two reviewers holding opposite positions
// on the occupancy index agreed on this independently: publishing organisations
// that journalists have already named, on no evidence of our own, is laundering
// their reporting through statistical furniture. The calibration set had become
// the output — a transparency project reduced to a bibliography of other
// people's work.
//
// These six bodies remain on the site, but as what they are: the BENCHMARK
// cases, cited to the reporting that established them, on the page that reports
// how many of them this machine can re-find. They are not leads and were never
// discovered here.
const PUBLISH_PRECEDENT_LEADS = false;
for (const w of (PUBLISH_PRECEDENT_LEADS ? (precedent?.findings?.watchlist || []) : [])) {
  const where = [...(w.currently_appears_as || [])].sort();
  if (!where.length) continue;
  add({
    id: `precedent-${String(w.organisation).toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 48)}`,
    generator: 'precedent',
    headline: `${w.organisation}, named in documented reporting, currently appears in: ${where.join(', ')}`,
    organisation: w.organisation,
    evidence: where.map((x) => ({ stage: x, register: null, what_we_found: `present in the ${x} register today` })),
    retrieval_path: {
      registers_joined: where.length,
      joins_on_spelled_names: Math.max(0, where.length - 1),
      required_an_foi_request: false,
      single_official_query: false,
      verdict: 'Assembled by joining the cited case to current registers on the organisation name.',
    },
    innocent_explanation: 'Appearing on this list is not an allegation and several of these bodies are cited in the source reporting as examples of ordinary, lawful structures. A body that was written about once will keep appearing in registers simply because it is still active.',
    strength: where.length,
    cited_in: 'scripts/data/known_cases.json',
  });
}

// --- 3. CHANGE --------------------------------------------------------------
// A diff claims an event, not a rate, so it has no base rate to die to. This is
// the only generator whose output is inherently timely.
const d = watch?.digest;
if (d && !d.first_run) {
  for (const x of d.parliamentary_groups?.secretariat_changed_hands || []) {
    add({
      id: `change-secretariat-${String(x.to?.name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 40)}`,
      generator: 'change',
      headline: `The secretariat of the parliamentary group “${x.to?.name}” changed hands: ${x.from?.host || '—'} → ${x.to?.host || '—'}`,
      organisation: x.to?.host || null,
        evidence: [{ stage: 'group_secretariat', register: 'Art. 63 ParlG register of parliamentary groups', what_we_found: `${x.from?.host || '—'} → ${x.to?.host || '—'}` }],
      retrieval_path: {
        registers_joined: 1,
        joins_on_spelled_names: 0,
        required_an_foi_request: false,
        single_official_query: false,
        verdict: 'The register is a monthly PDF that overwrites its predecessor, so this change is not in the official record at all — only in snapshots kept over time.',
      },
      innocent_explanation: 'Secretariats change for ordinary reasons — a staff move, a contract ending, a group reconstituting after an election. The register is also a monthly PDF, so a change may be a publication artefact rather than a real substitution.',
      strength: 3,
    });
  }
  for (const x of (d.interest_register?.newly_paid || [])) {
    add({
      id: `change-newly-paid-${String(x.to?.name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 32)}-${String(x.to?.interest || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 24)}`,
      generator: 'change',
      headline: `A declared mandate became remunerated: ${x.to?.name} — ${x.to?.interest}`,
      organisation: x.to?.interest || null,
        evidence: [{ stage: 'paid_mandate', register: 'Art. 11 ParlG register of interests', what_we_found: `${x.to?.name}: ${x.to?.role || 'declared'} — now flagged paid` }],
      retrieval_path: {
        registers_joined: 1, joins_on_spelled_names: 0, required_an_foi_request: false, single_official_query: false,
        verdict: 'The register publishes only its current state, so the change is visible only by comparing snapshots.',
      },
      innocent_explanation: 'A correction to an earlier omission is as likely as a new arrangement, and the register carries no declaration date — the change may have happened long before it was recorded.',
      strength: 2,
    });
  }
}

leads.sort((a, b) => b.strength - a.strength || String(a.organisation).localeCompare(String(b.organisation)));

const byGenerator = {};
for (const l of leads) byGenerator[l.generator] = (byGenerator[l.generator] || 0) + 1;
const byCondition = {};
for (const l of leads) for (const c of l.conditions) byCondition[c.condition] = (byCondition[c.condition] || 0) + 1;
// A condition with no leads is reported as zero rather than omitted. Reciprocity
// is empty because nothing here measures whether an opposing stake holds the
// same kind of role — that is a gap in the project, not an absence in the world,
// and a page that simply left the row out would imply the opposite.
for (const k of Object.keys(CONDITION)) if (!(k in byCondition)) byCondition[k] = 0;

const doc = {
  schema: 'watchdog-layer/leads@1',
  generated_at: new Date().toISOString(),
  what_this_is: 'System two, currently publishing no leads. Both of its naming generators are withdrawn, and the reason is the project\'s actual result — set out below.',
  // What survives eight rounds of review. Not "the registers cannot detect
  // capture" — a per-case field audit showed most misses were unwritten code.
  // These five are different: no detector could ever find them, because Swiss
  // law requires nobody to write the fact down. That claim is immune to "you
  // did not try hard enough", since for these there is nothing to try.
  // THREE, not five. A fact-check against Swiss law killed two of them, and
  // both failures were the project's recurring error: asserting Switzerland
  // records LESS than it does. "Pre-draft working groups have no roster" is
  // false — extra-parliamentary commissions are a public register under
  // Art. 57a-57f RVOG with members and, since 2016, their interest ties. And
  // "campaign money before 2022" was a claim this project had ALREADY retracted
  // once: Ticino legislated in 1998, Geneva 1999, Neuchâtel 2014. It was
  // reintroduced in a different file nine rounds after being corrected, which is
  // why scripts/data/retractions.json now exists.
  three_things_no_swiss_federal_register_records: [
    { fact: 'Who drafted a parliamentary intervention',
      registers_record: 'the submitting member and any co-signatories — never the author',
      shown_by: 'the Markwalder interpellation of June 2013, written under a Burson-Marsteller mandate for the Kazakh party Ak Zhol, exposed by the NZZ in May 2015 from the agency\'s internal documents. No register would have shown it.' },
    { fact: 'Gifts and hospitality accepted from third parties',
      registers_record: 'a paid/unpaid flag on a declared mandate, and no amount',
      shown_by: 'GRECO has asked Switzerland since 2017 to add gifts and sponsored trips to the declaration forms; the 2022 addendum still rates the recommendation only partly implemented. Official foreign TRAVEL is registered — Art. 9a V-PIB — so travel is not part of this gap.' },
    { fact: 'A member\'s capital holdings in a regulated company',
      registers_record: 'functions only. Art. 11 ParlG attaches to an office in a body, not to ownership',
      shown_by: 'the Büro\'s own answer to Motion 11.4209 (Jans, 23.12.2011) states there are no disclosure duties for capital participations, arguing such duties belong on the company under Art. 663c OR rather than on the shareholder. The National Council rejected the motion on 22 March 2013.' },
  ],
  we_cite_these_we_did_not_discover_them: 'All three are long-standing documented demands — named by GRECO, by Transparency International Schweiz, and by Parliament\'s own Büro. This project contributes a sourced statement of them, not their discovery, and it is background rather than a finding.',
  what_a_lobbyist_register_would_not_fix: 'The accreditation register actually proposed in Switzerland — Pa.Iv. 15.438 (Berberat), buried on 30 October 2020 — would have recorded none of these three. It would have shown that an agency held a mandate, never that the agency wrote the text. These three argue for a legislative footprint and for asset and gift declarations by members: duties on parliamentarians, not on lobbyists, and not what Switzerland has repeatedly voted down.',
  what_that_claim_is_not: 'It is not a claim that Swiss registers cannot detect lobbying. A per-case audit of the eleven cases this project fails to re-find classified 6 as unwritten code over data already held and 0 as pure access problems; of the 5 called register gaps, a later fact-check against Swiss law reduced them to 3.',
  the_finding_that_is_not_on_the_list_of_findings: {
    claim: 'WITHDRAWN as stated. A per-case field audit found that 6 of the 11 unre-found cases are unwritten code over data this project already holds, not facts the Swiss registers omit — so the shortfall is not attributable to the registers. What survives is narrower and is set out in three_things_no_swiss_federal_register_records.',
    evidence: {
      retrodictive: 'Of the 7 Swiss cases that name an organisation — the only ones a name-based re-find is defined for — detectors re-find 4, with the name and year in hand. The other 8 benchmark entries are 2 imported American techniques and 6 Swiss cases naming no body. This figure has been wrong in both directions: 11 of 15 by counting capability checks as re-finds, then 4 of 15 on a denominator that could never have been fully re-found.',
      prospective: 'Of every result this project computed prospectively — 5 findings and 24 committee-term cells — 0 clear their own multiple-comparison threshold.',
      why_that_gap_is_the_result: 'This is a detection limit, and the corrected numbers make it starker rather than softer. Even retrodictively — knowing the case, the body and the year — these registers surface fewer than a third of documented Swiss lobbying cases. Prospectively they surface none that clears its own threshold. The earlier framing, "the instrument works but cannot discriminate", was too kind to the instrument: at 4 of 15 the sensitivity claim does not stand either.',
    },
    the_sentence_this_project_must_never_write: '"We looked with every register and found no capture." That is a claim about Swiss lobbying which a null of unknown power cannot support, and it is the sentence an opponent of a lobbyist register would quote.',
    the_sentence_it_can_support: '"These registers cannot detect capture prospectively, and here is the measurement." Same data, opposite politics, and only the second is evidenced.',
  },
  the_contract: {
    fields: LEAD_CONTRACT,
    why: 'A lead names which of ADR-0009\'s conditions it speaks to and whose condition that is, the record rows behind it, what it cost to retrieve, and what would explain it with no interest acting at all. A claim missing the last of these has not been tested — the parliamentary-group finding this project nearly published died on exactly that omission.',
  },
  generators: {
    occupancy: { source: 'lead_register.json',
      // follows the consistency check on the current data; it has failed before and may fail again
      validated_by: register?.calibration?.not_falsified_by_the_documented_cases
        ? 'consistency check only — the documented journalism cases rank near the top of the same ranking, and the reporting threshold is taken from the weakest of them'
        : 'nothing — on the current data the documented cases no longer rank near the top (lead_register.json, calibration), so by its own rule the ranking is discarded and this generator emits no leads',
      not: 'a statistical test' },
    precedent: { source: 'precedent.json', validated_by: 'recall — 11 of 15 documented cases are re-found by the detectors', not: 'a statistical test' },
    change: { source: 'watch_digest.json', validated_by: 'construction — a diff claims an event, not a rate, so there is no base rate for it to die to', not: 'a statistical test' },
  },
  withheld: {
    generator: 'occupancy',
    would_have_published: (register?.novel_leads || []).filter((x) => x.category === 'interest organisation').length,
    why: 'An unrestricted audit against the source registers found at least 24 of 196 rows fusing legally distinct bodies (Pro Life merged with Swiss Life AG and credited with its donations; Kanton Zürich fused with five cantonal party sections), three of the ten stages reading one and the same register, the consultation stage covering 1% of its source, one stage contributing nothing, and a headline that moves by a factor of nine on one tuning constant. Two independent reviewers separately concluded the index measures organisational size.',
    what_would_lift_it: 'Stages proven independent of one another; every merge in the published set verified against the source; and a demonstration that the ranking survives size-matched controls.',
    the_audit: 'docs/decisions/0012-the-occupancy-index-failed-review.md',
  },
  what_this_layer_does_not_do: 'It computes no p-value and reports no rate. Every statistical flagship this project built was retired in review because a register of STANDING cannot answer a question about CONDUCT: asked how unusual something is, it returns how common that standing is. Those files remain published as reference and as refutations, and none of them is a lead.',
  stage_sequence: STAGE_SEQUENCE.map((ph) => ({ ...ph, labels: Object.fromEntries(ph.stages.map((x) => [x, SHORT[x]])) })),
  why_the_sequence_matters: 'The stages are published in the order the Swiss process runs them, so an occupancy can be read rather than only counted: two bodies holding the same number of stages hold different ones, and where in the process a body stands is the thing worth seeing.',
  coverage: { leads: leads.length, by_generator: byGenerator, by_condition: byCondition },
  conditions_not_yet_measured: {
    reciprocal: 'Nothing in this project yet tests whether an organisation with a registered opposing stake holds the same kind of role at the same stage. Until something does, no lead can speak to the reciprocity condition, and the count stays at zero rather than being quietly dropped from the page.',
  },
  change_generator_note: (watch?.digest?.first_run)
    ? 'The change generator produced nothing this run: the watch is holding its baseline snapshot and reports differences only from the next run onward. No change leads is the correct output, not a missing one.'
    : 'The change generator compares the registers against the previous snapshot; an empty result means nothing moved.',
  ethics: {
    not_an_accusation: true,
    framing: 'Every stage counted here is lawful and most are ordinary. A lead is a question addressed to a public record, never a finding against a person or a body.',
    right_of_reply: 'Any organisation named may request correction; corrections are published alongside the entry.',
    no_private_individuals: 'Leads name organisations. Natural persons appear only where the state itself publishes them in the role concerned — a parliamentarian\'s declaration, a pass sponsor.',
  },
  leads,
};
writeFileSync(`${OUT}/leads.json`, JSON.stringify(doc, null, 1));

console.log(`system two: ${leads.length} leads`);
console.log(`  by generator: ${Object.entries(byGenerator).map(([k, n]) => `${k} ${n}`).join(' · ')}`);
console.log(`  by condition: ${Object.entries(byCondition).map(([k, n]) => `${k} ${n} (${CONDITION[k].whose})`).join(' · ')}`);
console.log(`  change generator: ${watch?.digest?.first_run ? 'baseline held — no diff yet, which is the correct output' : 'diffed against the previous snapshot'}`);
console.log(`  layer check: leads.json is declared "${layerOf('leads.json')}"`);
for (const l of leads.slice(0, 8)) console.log(`   ${l.strength} · ${l.generator.padEnd(9)} ${l.headline.slice(0, 92)}`);
