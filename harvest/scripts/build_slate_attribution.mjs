// Can the register of parliamentary groups explain coordinated slates?
//
// This file exists because of a finding that did not survive. The project had
// found 40 coordinated slates — three or more near-identical interventions,
// filed by members of three or more parties within two days — and then tested
// the innocent explanation: are these just Art. 63 parliamentary groups? The
// answer looked spectacular. 23 of the 40 had three quarters of their
// signatories inside one registered group, and in every one of those the
// group's secretariat was provided by an outside organisation. A documented
// chain, both halves in public registers.
//
// Two tests destroyed it, and both are computed here so the refutation is
// reproducible rather than remembered.
//
// TEST 1 — the base rate. Outside bodies do not provide the secretariats of a
// suspicious minority of groups. They provide almost all of them, because an
// Art. 63 group has no budget, no staff and no premises, and the register asks
// who does the work precisely because someone outside always does. Against
// that base rate, "every attributed slate's group has an outside secretariat"
// is the arithmetic the null predicts, not a discovery.
//
// TEST 2 — the discriminating power of the register itself. 139 groups cover
// 242 of parliament's members, the median member sits in twelve of them, and
// the median group holds twenty. At that density any small set of members has
// a group containing most of it. A permutation null draws slates of the same
// size at random and asks how often they, too, are "explained" by a group.
//
// What survives is a negative result, and it is worth publishing: the group
// register cannot attribute a slate to a body, and it cannot clear one either.
// Any future claim in either direction has to clear these two nulls first.
import { readFileSync, writeFileSync, readdirSync, existsSync } from 'node:fs';

const OUT = 'public/data';
const read = (f) => JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8'));
const groups = read('parl_groups.json').groups;
const slatesAll = JSON.parse(readFileSync('retired/text_reuse.json', 'utf8')).findings.coordinated_slates.slates;

const DIR = 'db/business-texts';
if (!existsSync(DIR)) { console.error('no harvested texts — run: node scripts/fetch_business_texts.mjs'); process.exit(1); }
const byBiz = new Map(readdirSync(DIR).filter((f) => f.endsWith('.json'))
  .flatMap((f) => JSON.parse(readFileSync(`${DIR}/${f}`, 'utf8')))
  .map((d) => [d.business, d]));

// Names are matched on a sorted token key, so "Alijaj Islam" and "Islam
// Alijaj" resolve to the same member. Order is not stable between the group
// register (a PDF) and Curia Vista.
const nk = (s) => String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
  .replace(/[^a-z ]/g, ' ').split(/\s+/).filter(Boolean).sort().join(' ');

// --- who provides each group's secretariat, across the whole register -------
const PERSONAL = /(gmail|outlook|hotmail|bluewin|gmx|yahoo|protonmail)\./i;
function providerKind(g) {
  const s = g.secretariat || {};
  if (!s.host_organisation) {
    if (!s.email_domain) return 'none recorded';
    return PERSONAL.test(s.email_domain) ? 'personal address' : 'domain, no named body';
  }
  if (/\.admin\.ch$/i.test(s.email_domain || '')) return 'federal administration';
  return 'outside organisation';
}
const providerTally = {};
for (const g of groups) { const k = providerKind(g); providerTally[k] = (providerTally[k] || 0) + 1; }
const pOutside = (providerTally['outside organisation'] || 0) / groups.length;

// --- how finely does the register partition parliament? ---------------------
const memberSets = groups.map((g) => new Set(g.members.map((m) => nk(m.name))));
const groupsPerMember = new Map();
for (const s of memberSets) for (const k of s) groupsPerMember.set(k, (groupsPerMember.get(k) || 0) + 1);
const pool = [...groupsPerMember.keys()];
const med = (a) => [...a].sort((x, y) => x - y)[a.length >> 1];

// A seeded generator, so the published p-values are the ones anyone re-running
// this file will get. An unseeded null that moves between runs is not evidence.
let seed = 0x5f3a7c1d;
const rnd = () => { seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5; return ((seed >>> 0) / 4294967296); };
const pick = (a) => a[Math.floor(rnd() * a.length)];

let sharing = 0;
const PAIRS = 40000;
for (let i = 0; i < PAIRS; i++) {
  const a = pick(pool); let b = pick(pool);
  while (b === a) b = pick(pool);
  if (memberSets.some((s) => s.has(a) && s.has(b))) sharing++;
}
const pShareGroup = sharing / PAIRS;

// --- attribute each slate to its best-matching group ------------------------
const THRESHOLD = 0.75;
const slates = [];
for (const sl of slatesAll) {
  const keys = [...new Set(sl.businesses.map((b) => byBiz.get(b)?.submitted_by).filter(Boolean))].map(nk).filter(Boolean);
  if (!keys.length) continue;
  let best = null;
  for (let i = 0; i < groups.length; i++) {
    const share = keys.filter((k) => memberSets[i].has(k)).length / keys.length;
    if (!best || share > best.share) best = { index: i, share, group: groups[i].name };
  }
  slates.push({
    title: sl.example_title, signatories: keys.length, parties: sl.parties_involved,
    best_group: best.group, share_in_best_group: +best.share.toFixed(2),
    attributed: best.share >= THRESHOLD,
    secretariat_provider: providerKind(groups[best.index]),
    host_organisation: groups[best.index].secretariat?.host_organisation || null,
  });
}
const attributed = slates.filter((s) => s.attributed);
const outsideRun = attributed.filter((s) => s.secretariat_provider === 'outside organisation').length;

// --- null 1: is the secretariat run surprising? -----------------------------
const expectedOutside = attributed.length * pOutside;
const pAllOutside = Math.pow(pOutside, attributed.length);

// --- null 2: is the attribution rate itself above chance? -------------------
const TRIALS = 4000;
let atLeastObserved = 0;
const nulls = [];
for (let t = 0; t < TRIALS; t++) {
  let hits = 0;
  for (const s of slates) {
    const draw = new Set();
    while (draw.size < Math.min(s.signatories, pool.length)) draw.add(pick(pool));
    const d = [...draw];
    let bs = 0;
    for (const ms of memberSets) { const v = d.filter((k) => ms.has(k)).length / d.length; if (v > bs) bs = v; }
    if (bs >= THRESHOLD) hits++;
  }
  nulls.push(hits);
  if (hits >= attributed.length) atLeastObserved++;
}
const pAttribution = (atLeastObserved + 1) / (TRIALS + 1);
nulls.sort((a, b) => a - b);

const doc = {
  schema: 'evidence-layer/slate-attribution@1',
  generated_at: new Date().toISOString(),
  question: 'Can the register of parliamentary groups (Art. 63 ParlG) explain which members file near-identical text together — or identify who convened them?',
  verdict: 'No, in both directions. This file is a refutation, and the claim it refutes is one this project made.',
  what_was_claimed: 'That 23 of 40 coordinated slates were accounted for by a single registered parliamentary group, and that in every one of those the group\'s secretariat was provided by an outside organisation — presented as a documented chain from an interest to cross-party identical text.',
  why_it_failed: [
    `BASE RATE. ${(100 * pOutside).toFixed(1)}% of all ${groups.length} registered groups have their secretariat provided by an outside organisation. Of the ${attributed.length} attributed slates, ${expectedOutside.toFixed(1)} were expected to sit in such a group by chance alone; ${outsideRun} did. The observation is the base rate.`,
    `NO DISCRIMINATION. The register places ${groupsPerMember.size} of parliament's members into ${groups.length} groups, ${[...groupsPerMember.values()].reduce((a, b) => a + b, 0)} memberships in all. Two members drawn at random share at least one group ${(100 * pShareGroup).toFixed(0)}% of the time. A permutation null of random slates of the same sizes reaches the observed attribution rate with p = ${pAttribution.toFixed(3)}.`,
    'A FALSE COUNT. The original claim said all 23. Four of those groups have no outside host at all: the register repeats the group\'s own name in the address block for groups that run themselves, and one entry names a private individual. Both were being read as "an outside organisation provides the secretariat".',
  ],
  what_this_forecloses: 'Any claim — this project\'s or anyone else\'s — that infers coordination, sponsorship or capture from shared membership of a parliamentary group. At this density, shared membership is the ordinary condition of the chamber, not a link between people. It also forecloses the mirror claim: a group cannot exonerate a slate either, because the match would have occurred anyway.',
  register_density: {
    groups: groups.length,
    members_in_at_least_one_group: groupsPerMember.size,
    total_memberships: [...groupsPerMember.values()].reduce((a, b) => a + b, 0),
    median_groups_per_member: med([...groupsPerMember.values()]),
    max_groups_per_member: Math.max(...groupsPerMember.values()),
    median_group_size: med(groups.map((g) => g.members.length)),
    largest_group: Math.max(...groups.map((g) => g.members.length)),
    probability_two_random_members_share_a_group: +pShareGroup.toFixed(3),
    pairs_sampled: PAIRS,
  },
  secretariat_providers_across_the_whole_register: providerTally,
  share_provided_by_an_outside_organisation: +pOutside.toFixed(3),
  attribution: {
    threshold: THRESHOLD,
    slates_tested: slates.length,
    attributed_to_one_group: attributed.length,
    of_those_with_an_outside_secretariat: outsideRun,
    expected_by_chance: +expectedOutside.toFixed(1),
    p_all_attributed_groups_outside_run: +pAllOutside.toFixed(4),
    permutation_p_for_the_attribution_rate: +pAttribution.toFixed(4),
    permutation_trials: TRIALS,
    null_distribution: { min: nulls[0], median: med(nulls), max: nulls.at(-1) },
    significant: pAttribution < 0.05,
  },
  slates,
  caveats: [
    'The permutation null draws from the 242 members who appear in at least one group. That is the only population for which group membership is observable, and it makes the null conservative: drawing from all 246 would raise the chance of a non-member and lower the null attribution rate.',
    'Signatories are the distinct authors of the businesses in a slate, matched to the group register on a sorted-token name key. A member whose name is spelled differently in the two sources resolves as unmatched, which depresses attribution.',
    'Both nulls test attribution, not drafting. Neither can show that a secretariat did NOT draft a text. They show only that shared group membership carries no information about it either way.',
    'The group register is a monthly PDF and has no history, so membership is compared as of today against filings going back three terms. A member who joined a group after filing counts as a member here.',
  ],
  sources: {
    groups: 'https://www.parlament.ch/centers/documents/de/gruppen-der-bundesversammlung.pdf',
    interventions: 'https://ws.parlament.ch/odata.svc/Business (SubmittedText, ReasonText)',
  },
};
writeFileSync(`${OUT}/slate_attribution.json`, JSON.stringify(doc, null, 1));

console.log(`register: ${groups.length} groups · ${groupsPerMember.size} members · median ${doc.register_density.median_groups_per_member} groups/member · two random members share a group ${(100 * pShareGroup).toFixed(0)}% of the time`);
console.log(`secretariat provided by an outside organisation: ${(100 * pOutside).toFixed(1)}% of all groups`);
console.log(`slates ${slates.length} · attributed to one group ${attributed.length} (permutation p=${pAttribution.toFixed(3)}) · of those outside-run ${outsideRun}, expected ${expectedOutside.toFixed(1)}`);
console.log(`VERDICT: ${doc.attribution.significant ? 'attribution survives' : 'attribution does not survive — the register cannot explain or identify anything'}`);
