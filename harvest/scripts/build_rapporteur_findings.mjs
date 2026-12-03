// Rapporteurs: who PRESENTS a bill to the chamber, while paid by the sector it
// governs.
//
// The rapporteur (Berichterstatter/in) speaks for the committee, frames the
// business for the whole chamber, and answers questions on it. It is one of the
// most consequential roles in Swiss lawmaking and one of the least examined —
// far more directional than casting one vote among two hundred.
//
// This asks a factual question of two public records: was this member, when
// presenting this business, also declaring a PAID mandate in the same policy
// domain? A match is not misconduct — in a militia parliament committees
// deliberately choose rapporteurs with domain expertise, and that expertise
// usually comes from working in the domain. It is a disclosure question, not
// an accusation, and the answer belongs in public rather than in nobody's hands.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { classifyBillCached } from './lib/metrics.mjs';

const ODATA = 'https://ws.parlament.ch/odata.svc';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function getAll(entity, filter) {
  const out = [];
  for (let skip = 0; ; skip += 1000) {
    const url = `${ODATA}/${entity}?$filter=${encodeURIComponent(filter)}&$top=1000&$skip=${skip}&$format=json`;
    const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(60000) });
    if (!r.ok) throw new Error(`${entity} HTTP ${r.status}`);
    const d = (await r.json()).d;
    const rows = Array.isArray(d) ? d : d.results;
    out.push(...rows);
    process.stdout.write(`\r  ${entity}: ${out.length}`);
    if (rows.length < 1000) break;
    await sleep(250);
  }
  console.log();
  return out;
}

const CACHE = 'db/rapporteurs.json';
let raw;
if (existsSync(CACHE)) {
  raw = JSON.parse(readFileSync(CACHE, 'utf8'));
  console.log(`  rapporteurs: ${raw.length} (cached)`);
} else {
  raw = await getAll('Rapporteur', "Language eq 'DE'");
  writeFileSync(CACHE, JSON.stringify(raw));
}

const overrides = JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8')).sectors;
const register = JSON.parse(readFileSync('public/data/person_interest.json', 'utf8'));

// paid ties per member, classified into policy sectors
const paidBySector = new Map();   // personNumber -> Map(sector -> [interest])
for (const r of register) {
  if (!r.paid) continue;
  const sec = classifyBillCached(r.interest, overrides);
  if (!sec) continue;
  if (!paidBySector.has(r.person_number)) paidBySector.set(r.person_number, new Map());
  const m = paidBySector.get(r.person_number);
  if (!m.has(sec)) m.set(sec, []);
  m.get(sec).push(r);
}

const seen = new Set();
const assignments = [], matches = [];
let classified = 0;
for (const x of raw) {
  const pn = x.MemberCouncilNumber, title = x.BusinessTitle;
  if (!pn || !title) continue;
  const key = `${pn}|${x.BusinessNumber}|${x.IdBill}`;
  if (seen.has(key)) continue;                 // the entity repeats per bill/language
  seen.add(key);
  const sector = classifyBillCached(title, overrides);
  assignments.push({ pn, name: `${x.FirstName} ${x.LastName}`.trim(), business: x.BusinessNumber, title, sector });
  if (!sector) continue;
  classified++;
  const ties = paidBySector.get(pn)?.get(sector);
  if (ties?.length) {
    matches.push({
      member: `${x.FirstName} ${x.LastName}`.trim(),
      person_number: pn,
      business_number: x.BusinessNumber,
      business_title: title,
      sector,
      paid_interests_in_same_sector: ties.map((t) => ({ interest: t.interest, role: t.role })),
      sources: {
        rapporteur: `${ODATA}/Rapporteur`,
        interest_register: `${ODATA}/PersonInterest`,
        business: `https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=${x.BusinessNumber}`,
      },
    });
  }
}

// per-member summary (how concentrated is this?)
const byMember = new Map();
for (const m of matches) {
  if (!byMember.has(m.member)) byMember.set(m.member, { member: m.member, person_number: m.person_number, n: 0, sectors: new Set() });
  const e = byMember.get(m.member); e.n++; e.sectors.add(m.sector);
}
const leaders = [...byMember.values()].map((e) => ({ ...e, sectors: [...e.sectors] })).sort((a, b) => b.n - a.n);

const doc = {
  schema: 'evidence-layer/rapporteur@1',
  generated_at: new Date().toISOString(),
  question: 'Did a member presenting a business to the chamber hold a declared PAID mandate in that business\'s policy domain?',
  method: 'Rapporteur assignments joined to the official interest register by person number. Business titles and declared interests are both labelled by the reviewed keyword sector classifier; a match means both fall in the same sector.',
  reproducibility: 'Recomputable from the parlament.ch OData Rapporteur and PersonInterest entities plus scripts/data/sector_overrides.json.',
  coverage: {
    rapporteur_assignments: assignments.length,
    with_a_classifiable_sector: classified,
    members_with_at_least_one_match: leaders.length,
    matches: matches.length,
  },
  ethics: {
    not_an_accusation: true,
    framing: 'Committees deliberately appoint rapporteurs with domain expertise, and in a militia parliament that expertise usually comes from working in the domain. These rows are a disclosure question, not a finding of misconduct.',
    right_of_reply: 'Any person named may request correction; corrections are published alongside the entry.',
  },
  caveats: [
    'Sector labels come from a keyword classifier over titles and interest names; both sides can be mislabelled, so every row must be read against its two sources.',
    'The register is a present-day snapshot: a rapporteur assignment from an earlier term cannot be assumed contemporaneous with the mandate.',
    'Absence of a match means only that these records do not state one.',
  ],
  matches,
};
writeFileSync('public/data/rapporteur_findings.json', JSON.stringify(doc, null, 1));
console.log(`assignments: ${assignments.length} · classifiable: ${classified} · matches: ${matches.length} across ${leaders.length} members`);
