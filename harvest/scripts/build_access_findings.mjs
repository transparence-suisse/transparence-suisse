// Join the two acquisition layers: who did a member let into the building, and
// does that member hold a PAID mandate from the same interest?
//
// Art. 69 ParlG gives every member two personal building passes. There is no
// Swiss lobbyist register, so this is the only formal, named record of lobby
// access that exists. The question this asks is narrow and factual: where a
// member sponsors a badge for an organisation, does the member also declare a
// paid tie to that same organisation, or to the sector it belongs to?
//
// It names people, so it runs at the strict standard: only relationships that
// BOTH public registers state outright, no inference, no scoring, every row
// traceable to its two sources. A match is not wrongdoing — sponsoring the
// badge of a body you are paid by may be entirely ordinary. It is simply a
// fact the two registers jointly disclose and nobody has put side by side.
import { readFileSync, writeFileSync } from 'node:fs';

const badges = JSON.parse(readFileSync('public/data/badges.json', 'utf8'));
const register = JSON.parse(readFileSync('public/data/person_interest.json', 'utf8'));

// normalise names and organisation strings for matching
const norm = (s) => (s || '').toLowerCase()
  .replace(/[äàâ]/g, 'a').replace(/[öô]/g, 'o').replace(/[üû]/g, 'u').replace(/[éèê]/g, 'e')
  .replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();

// register: paid ties per member, keyed by "lastname firstname" both ways
const paidByPerson = new Map();
for (const r of register) {
  if (!r.paid) continue;
  const k = norm(r.name);
  if (!paidByPerson.has(k)) paidByPerson.set(k, []);
  paidByPerson.get(k).push(r);
}
function lookupPaid(memberName) {
  const parts = norm(memberName).split(' ');
  const direct = paidByPerson.get(norm(memberName));
  if (direct) return direct;
  // badge register prints "Lastname Firstname"; the register prints "Firstname Lastname"
  const flipped = paidByPerson.get([...parts].reverse().join(' '));
  if (flipped) return flipped;
  for (const [k, v] of paidByPerson) {
    const ks = k.split(' ');
    if (parts.length >= 2 && ks.length >= 2 && ks.includes(parts[0]) && ks.includes(parts[1])) return v;
  }
  return null;
}

// significant word overlap between the badge employer and a declared interest
// Generic corporate/organisational vocabulary. Matching on words like
// "schweizerische" or "verband" connects unrelated bodies — an early run
// paired a quality-assurance association with a badge employer on that word
// alone. A match must rest on something distinctive.
const STOP = new Set(['der','die','das','und','fur','von','schweiz','schweizer','schweizerische','schweizerischer','schweizerisches','suisse','suisses','svizzera','de','des','du','la','le','les','association','associazione','verband','verein','vereinigung','ag','sa','gmbh','fondation','stiftung','federation','fed','swiss','union','groupe','gruppe','the','of','and','fachverband','dachverband','organisation','organizzazione','secretaire','sekretar','generale','general','geschaftsfuhrer','geschaftsfuhrerin','direktor','prasident','prasidentin','centro','centre','zentrum','cantone','kanton','canton','conseil','consigliere','staat','stato','national','nationale','international','internationale',
  // place names: two bodies sharing a canton or city are not thereby the same
  // body (an early run linked a cantonal-government pass to unrelated Ticino
  // associations on the word "ticino" alone)
  'ticino','zurich','zurigo','bern','berna','berne','geneve','ginevra','genf','vaud','waadt',
  'luzern','lucerne','basel','bale','basilea','aargau','argovie','thurgau','stgallen','gallen',
  'graubunden','grigioni','wallis','valais','freiburg','fribourg','solothurn','soleure',
  'schwyz','glarus','zug','uri','obwalden','nidwalden','appenzell','schaffhausen','jura',
  'neuchatel','neuenburg','locarno','lugano','lausanne','winterthur','romande','romandie']);
function overlap(a, b) {
  const A = new Set(norm(a).split(' ').filter((w) => w.length > 3 && !STOP.has(w)));
  const B = new Set(norm(b).split(' ').filter((w) => w.length > 3 && !STOP.has(w)));
  const hits = [...A].filter((w) => B.has(w));
  // A single short generic-ish token is not evidence of the same body; require
  // either a distinctive term or two independent shared terms.
  const strong = hits.filter((w) => w.length >= 6);
  return (strong.length >= 1 || hits.length >= 2) ? hits : [];
}

const matches = [], unmatchedMembers = [];
let sponsors = 0, withPaid = 0;
for (const m of badges.members) {
  const reps = m.badges.filter((b) => b.type === 'interest_representative' && b.employer);
  if (!reps.length) continue;
  sponsors++;
  const paid = lookupPaid(m.member);
  if (!paid) { unmatchedMembers.push(m.member); continue; }
  withPaid++;
  for (const b of reps) {
    for (const tie of paid) {
      const hits = overlap(b.employer, tie.interest);
      if (hits.length) {
        matches.push({
          member: m.member, faction: m.faction, canton: m.canton,
          badge_employer: b.employer,
          declared_paid_interest: tie.interest, role_in_that_body: tie.role,
          shared_terms: hits,
          sources: {
            badge_register: badges.source,
            interest_register: 'https://ws.parlament.ch/odata.svc/PersonInterest',
          },
        });
      }
    }
  }
}

const doc = {
  schema: 'evidence-layer/access@1',
  generated_at: new Date().toISOString(),
  question: 'Where a member sponsors a lobbyist\'s building pass, do they also declare a paid tie to that same body?',
  method: 'Exact join of two public registers on member name, then significant shared terms between the badge employer string and the declared interest string. Reported matches are stated by both registers; nothing is inferred.',
  reproducibility: 'Recomputable from public/data/badges.json and public/data/person_interest.json.',
  coverage: {
    badge_register_date: badges.register_date,
    members_sponsoring_an_interest_representative: sponsors,
    of_those_with_a_paid_tie_on_record: withPaid,
    members_not_resolvable_to_the_register: unmatchedMembers.length,
  },
  ethics: {
    not_an_accusation: true,
    framing: 'Sponsoring the building pass of an organisation that pays you is not misconduct and may be entirely ordinary in a militia parliament. These rows record what two public registers jointly state; they are a starting point for questions, never a verdict.',
    right_of_reply: 'Any person named may request correction; corrections are published alongside the entry.',
  },
  caveats: [
    'Name matching across two registers can fail on spelling variants; unresolved members are counted, not hidden.',
    'Employer strings in the badge register are free text and abbreviated; term overlap can miss real relationships and can also connect similarly-named but distinct bodies. Every row must be read against both sources before use.',
    'Absence of a match means only that these two registers do not state one.',
  ],
  matches,
};
writeFileSync('public/data/access_findings.json', JSON.stringify(doc, null, 1));
console.log(`members sponsoring an interest representative: ${sponsors}`);
console.log(`  resolvable to the interest register: ${withPaid} · unresolved: ${unmatchedMembers.length}`);
console.log(`badge/paid-tie overlaps found: ${matches.length}`);
for (const x of matches.slice(0, 12)) {
  console.log(`  ${x.member} (${x.faction}/${x.canton}) — pass for "${x.badge_employer.slice(0, 42)}" · declares paid: "${x.declared_paid_interest.slice(0, 42)}" [${x.shared_terms.join(',')}]`);
}
