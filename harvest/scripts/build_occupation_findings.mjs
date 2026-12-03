// Main employment, not side mandates.
//
// The register of interests (PersonInterest) lists mandates a member holds
// ALONGSIDE the seat. The occupation register (PersonOccupation) lists the job
// they actually do, with the employer's name — a field the interest register
// does not have. For a militia parliament that is the more consequential
// declaration: a side mandate on a board is a few days a year, an employer is
// where the person spends the week.
//
// What can honestly be asked of it:
//   1. How complete is it, and what kind of employer do members have?
//   2. Do members sit on the committee that regulates their own employer?
//   3. Do the two registers agree — is a declared employer also declared as an
//      interest binding?
//
// What CANNOT be asked of it: departure. Only 3 of 239 rows carry an end date,
// so this is a snapshot of current jobs, not a career history. The revolving
// door — members leaving parliament into the sector they regulated — is NOT
// answerable from this source, and the negative is recorded here rather than
// approximated with something that looks like an answer.
import { readFileSync, writeFileSync } from 'node:fs';
import { classifyBillCached, committeeDomain } from './lib/metrics.mjs';

const OUT = 'public/data';
const read = (f) => JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8'));
const occupations = read('occupations.json');
const register = read('person_interest.json');
const stints = read('person_committee_history.json');
const politicians = read('politicians.json');
const overrides = JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8')).sectors;

const TODAY = new Date().toISOString().slice(0, 10);
const currentStints = stints.filter((s) => s.from && s.from <= TODAY && (!s.to || s.to >= TODAY));
const seated = new Set(currentStints.map((s) => s.person_number));
const seatsOf = new Map();
for (const s of currentStints) {
  if (!seatsOf.has(s.person_number)) seatsOf.set(s.person_number, []);
  seatsOf.get(s.person_number).push(s.committee);
}

const active = occupations.filter((o) => seated.has(o.person_number));
const SELF = /^(selbst|independ|indépend|autonom|mandat|divers)/i;

// --- 1. what the register contains ----------------------------------------
const members = new Set(active.map((o) => o.person_number));
const withEmployer = active.filter((o) => o.employer && !SELF.test(o.employer.trim()));
const selfEmployed = active.filter((o) => o.employer && SELF.test(o.employer.trim()));
const census = {
  sitting_members_with_a_committee_seat: seated.size,
  members_declaring_an_occupation: members.size,
  declaration_coverage: +(members.size / seated.size).toFixed(3),
  rows: active.length,
  rows_naming_an_employer: withEmployer.length,
  rows_declaring_self_employment: selfEmployed.length,
  rows_with_no_employer_named: active.length - withEmployer.length - selfEmployed.length,
  distinct_employers: new Set(withEmployer.map((o) => o.employer)).size,
  rows_carrying_an_end_date: occupations.filter((o) => o.end).length,
};

// --- 2. employer sector against committee remit ---------------------------
// Both halves are register facts; only the sector label is inferred, by the
// same keyword classifier used everywhere else in this project.
const nameOf = new Map(politicians.map((p) => [p.person_number ?? p.id, p.name]));
const overlaps = [];
let classifiedEmployers = 0;
for (const o of withEmployer) {
  const sector = classifyBillCached(o.employer, overrides);
  if (!sector) continue;
  classifiedEmployers++;
  const seats = seatsOf.get(o.person_number) || [];
  const matching = seats.filter((c) => classifyBillCached(committeeDomain(c), overrides) === sector);
  if (!matching.length) continue;
  overlaps.push({
    person_number: o.person_number,
    name: nameOf.get(o.person_number) || null,
    employer: o.employer,
    job_title: o.job_title || o.occupation,
    sector,
    committees: matching,
    profile_url: `https://www.parlament.ch/de/biografie?CouncillorId=${o.person_number}`,
    occupation_source: 'https://ws.parlament.ch/odata.svc/PersonOccupation',
    committee_source: 'https://ws.parlament.ch/odata.svc/MemberCommitteeHistory',
  });
}

// --- 3. do the two registers agree? ---------------------------------------
// Not a compliance test. Art. 11 ParlG requires declaring professional activity
// AND interest bindings, and they are different questions: an employer need not
// be an interest binding. This measures whether a reader consulting only one of
// the two registers would see the employer at all.
const norm = (x) => (x || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
const GENERIC = new Set(['ag', 'sa', 'gmbh', 'sarl', 'srl', 'und', 'der', 'die', 'das', 'von', 'schweiz', 'schweizer', 'schweizerische', 'suisse', 'de', 'des', 'du', 'la', 'le', 'les', 'swiss', 'group', 'gruppe', 'holding', 'verband', 'verein', 'association']);
const tokens = (x) => new Set(norm(x).split(' ').filter((w) => w.length >= 4 && !GENERIC.has(w)));
const interestsBy = new Map();
for (const r of register) {
  if (!interestsBy.has(r.person_number)) interestsBy.set(r.person_number, []);
  interestsBy.get(r.person_number).push(r.interest);
}
let alsoInInterests = 0, notInInterests = 0, noInterestsAtAll = 0;
for (const o of withEmployer) {
  const mine = interestsBy.get(o.person_number) || [];
  if (!mine.length) noInterestsAtAll++;
  const A = tokens(o.employer);
  const hit = A.size && mine.some((i) => { const B = tokens(i); return [...A].some((w) => B.has(w)); });
  if (hit) alsoInInterests++; else notInInterests++;
}

// --- public-affairs employers: counted, deliberately not named -------------
// Whether a firm's business is public affairs is a judgement about the firm,
// not a fact either register states. Under the naming standard used throughout
// this project — name a person only for facts two public registers state
// outright — that judgement cannot carry a name, so the rule and the count are
// published and the individuals are not.
const PA = /(reputation|kommunikation|communication|kampagne|campagne|public affairs|lobby)/i;
const paMatches = withEmployer.filter((o) => PA.test(o.employer) && !/generalagentur/i.test(o.employer));

const doc = {
  schema: 'evidence-layer/occupation@1',
  generated_at: new Date().toISOString(),
  question: 'What do sitting parliamentarians do for a living, who pays them, and does it overlap with what their committee regulates?',
  census,
  findings: {
    employer_matches_committee_remit: {
      employers_classified_into_a_sector: classifiedEmployers,
      members_whose_employer_sector_matches_a_committee_they_sit_on: overlaps.length,
      cases: overlaps,
    },
    // The headline of this module. The register of interests is the document
    // journalists, Lobbywatch and this project itself read to answer "who pays
    // this member". It turns out to be the wrong document for the question:
    // most members' actual employer is not in it. The employer is public — it
    // is just filed somewhere else, in a register almost nobody reads.
    employer_invisible_in_the_interest_register: {
      // ROWS and MEMBERS are different populations and only rows were
      // published. "101 of 151 sitting members" was a row count; a member with
      // two declared employers counted twice.
      employer_rows: withEmployer.length,
      members_naming_an_employer: new Set(withEmployer.map((o) => o.person_number)).size,
      also_appearing_in_the_interest_register: alsoInInterests,
      appearing_only_in_the_occupation_register: notInInterests,
      share_invisible: withEmployer.length ? +(notInInterests / withEmployer.length).toFixed(3) : null,
      members_naming_an_employer_but_declaring_no_interest_bindings_at_all: noInterestsAtAll,
      claim: `${notInInterests} of ${withEmployer.length} declared employer ROWS (${(100 * notInInterests / (withEmployer.length || 1)).toFixed(0)}%) do not appear anywhere in that member's register of interests. Both facts are public and both come from the parliamentary service; they are filed in two different registers, and the one that is read is not the one carrying the employer.`,
      not_a_breach: 'Art. 11 ParlG requires declaring professional activity and interest bindings separately. A member whose employer is absent from the interest register has not necessarily failed to declare anything — the employer is declared, in the occupation register. What this measures is the completeness of the document the public actually consults, not any member\'s compliance.',
      matching: 'An employer counts as visible when a distinctive token of its name (four characters or more, excluding legal forms and country words) also appears in one of that member\'s declared interest bindings. The matcher UNDER-detects rather than over-detects — an employer named differently in the two registers reads as invisible — so the true share is somewhat lower than stated.',
    },
    public_affairs_employers: {
      rule: String(PA),
      matches: paMatches.length,
      share_of_employers: withEmployer.length ? +(paMatches.length / withEmployer.length).toFixed(3) : null,
      names_withheld: true,
      why: 'Classifying a firm as a public-affairs business is an inference about the firm. No public register states it, so it does not meet the standard this project requires before attaching a name.',
    },
    revolving_door: {
      answerable: false,
      reason: `The occupation register carries an end date on only ${census.rows_carrying_an_end_date} of ${occupations.length} rows, so it records current jobs and not career histories. Departures from parliament into a regulated sector cannot be measured from it, and no proxy is substituted.`,
    },
  },
  caveats: [
    'The occupation register is self-declared and, unlike the interest register, carries no paid flag and no modification history beyond the start date.',
    'Employer sector labels come from a keyword classifier over the employer NAME. A company whose name says nothing about its business (a holding, a family name, an initialism) cannot be classified and is silently absent from the overlap count, which is therefore a floor.',
    'Sitting on the committee that regulates your employer is not a breach of any rule and is a predictable consequence of a militia parliament staffed by people with outside careers. It is published because it is the kind of fact a reader should be able to look up, not because it implies anything about a member\'s conduct.',
    'Coverage is incomplete: not every sitting member has filed an occupation, so absence from these lists means nothing.',
    `The occupation register is small — ${occupations.length} rows in total. Every proportion here rests on that.`,
  ],
  sources: {
    occupations: 'https://ws.parlament.ch/odata.svc/PersonOccupation',
    interests: 'https://ws.parlament.ch/odata.svc/PersonInterest',
    committees: 'https://ws.parlament.ch/odata.svc/MemberCommitteeHistory',
  },
};
writeFileSync(`${OUT}/occupation_findings.json`, JSON.stringify(doc, null, 1));
console.log(`occupations: ${census.members_declaring_an_occupation}/${census.sitting_members_with_a_committee_seat} members declare (${(100 * census.declaration_coverage).toFixed(0)}%) · ${census.rows_naming_an_employer} name an employer · ${census.distinct_employers} distinct`);
console.log(`employer sector matches a committee remit: ${overlaps.length} members (of ${classifiedEmployers} classifiable employers)`);
console.log(`employer NOT findable in the interest register: ${notInInterests}/${withEmployer.length} (${(100 * notInInterests / (withEmployer.length || 1)).toFixed(0)}%) · ${noInterestsAtAll} declare an employer and no interest bindings at all`);
console.log(`public-affairs-shaped employers: ${paMatches.length} (names withheld by rule)`);
