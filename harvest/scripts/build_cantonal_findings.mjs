// What the cantonal registers show that the federal one cannot.
//
// Three cantons publish their members' interest ties as open data. Together
// they carry more declarations than the entire federal register — from three
// cantons out of twenty-six. That alone says something about where the
// unwatched surface is.
//
// The question worth asking of them is not "who has the most mandates" but
// which bodies hold ties at MORE THAN ONE LEVEL. A federal register cannot see
// a cantonal tie and a cantonal register cannot see a federal one, so an
// organisation sitting in both is invisible to each — and the multi-level reach
// is precisely what an interest group builds.
import { readFileSync, writeFileSync } from 'node:fs';
import { sameBody, norm, keys } from './lib/orgmatch.mjs';

const OUT = 'public/data';
const read = (f) => { try { return JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')); } catch { return null; } };
const cantonal = read('cantonal_interests.json');
const federal = read('person_interest.json') || [];
const rows = cantonal?.declarations || [];

// --- census ----------------------------------------------------------------
const perCanton = {};
for (const r of rows) {
  (perCanton[r.canton] ??= { canton: r.canton, parliament: r.parliament, declarations: 0, members: new Set(), organisations: new Set() });
  const e = perCanton[r.canton];
  e.declarations++; e.members.add(r.member); e.organisations.add(norm(r.interest));
}
const census = Object.values(perCanton).map((e) => ({
  canton: e.canton, parliament: e.parliament,
  declarations: e.declarations, members: e.members.size, organisations: e.organisations.size,
  declarations_per_member: +(e.declarations / e.members.size).toFixed(1),
})).sort((a, b) => b.declarations - a.declarations);

// --- blocking, so 3,338 x 1,980 stays tractable -----------------------------
const cantonalOrgs = new Map();          // normalised -> { name, cantons:Set, members:Set }
for (const r of rows) {
  const k = norm(r.interest);
  if (!k || k.length < 4) continue;
  if (!cantonalOrgs.has(k)) cantonalOrgs.set(k, { name: r.interest, cantons: new Set(), members: new Set() });
  const e = cantonalOrgs.get(k);
  if (r.interest.length < e.name.length) e.name = r.interest;
  e.cantons.add(r.canton); e.members.add(`${r.canton}|${r.member}`);
}
const block = new Map();
for (const [k, e] of cantonalOrgs) for (const t of keys(e.name)) {
  if (!block.has(t)) block.set(t, new Set());
  block.get(t).add(k);
}
const findCantonal = (name) => {
  const cand = new Set();
  for (const t of keys(name)) for (const k of block.get(t) || []) cand.add(k);
  for (const k of cand) if (sameBody(cantonalOrgs.get(k).name, name)) return cantonalOrgs.get(k);
  return null;
};

// --- bodies present at both levels -----------------------------------------
const bothLevels = new Map();
for (const f of federal) {
  const hit = findCantonal(f.interest);
  if (!hit) continue;
  const k = norm(hit.name);
  if (!bothLevels.has(k)) bothLevels.set(k, { organisation: hit.name, cantons: [...hit.cantons].sort(), cantonal_members: hit.members.size, federal_declarations: 0, federal_paid: 0, federal_members: new Set() });
  const e = bothLevels.get(k);
  e.federal_declarations++;
  if (f.paid) e.federal_paid++;
  e.federal_members.add(f.name);
}
const multiLevel = [...bothLevels.values()]
  .map((e) => ({ ...e, federal_members: e.federal_members.size, levels: 1 + e.cantons.length }))
  .sort((a, b) => b.levels - a.levels || (b.federal_members + b.cantonal_members) - (a.federal_members + a.cantonal_members));

// --- bodies in more than one canton ----------------------------------------
const crossCanton = [...cantonalOrgs.values()].filter((e) => e.cantons.size >= 2)
  .map((e) => ({ organisation: e.name, cantons: [...e.cantons].sort(), members: e.members.size }))
  .sort((a, b) => b.cantons.length - a.cantons.length || b.members - a.members);

const fedDeclPerMember = federal.length && new Set(federal.map((r) => r.person_number)).size
  ? +(federal.length / new Set(federal.map((r) => r.person_number)).size).toFixed(1) : null;

const doc = {
  schema: 'evidence-layer/cantonal-findings@1',
  generated_at: new Date().toISOString(),
  question: 'Which interest organisations hold ties at more than one level of the Swiss state, where no single register can see them?',
  coverage: {
    cantons_publishing_a_machine_readable_register: census.length,
    of_cantons: 26,
    cantonal_declarations: rows.length,
    federal_declarations: federal.length,
    cantonal_members: new Set(rows.map((r) => `${r.canton}|${r.member}`)).size,
    per_canton: census,
    federal_declarations_per_member: fedDeclPerMember,
  },
  findings: {
    organisations_at_both_levels: {
      count: multiLevel.length,
      what_it_means: 'A federal register cannot see a cantonal tie and a cantonal register cannot see a federal one. An organisation holding both is invisible to each, and multi-level reach is exactly what an interest group builds.',
      cases: multiLevel.slice(0, 60),
    },
    organisations_in_several_cantons: { count: crossCanton.length, cases: crossCanton.slice(0, 40) },
    what_is_missing_entirely: [
      'Twenty-three cantons publish no machine-readable register of members\' interests.',
      'Twenty-three of twenty-six cantons disclose no campaign or party finance at all. Three legislated before the Confederation did — Ticino 1998, Geneva 1999, Neuchâtel 2014 — and an earlier version of this file stated the universal "no canton discloses", which is false and was corrected after review.',
      'No canton keeps a lobby register, a building-access register or a record of parliamentary group secretariats.',
    ],
  },
  caveats: [
    'Three cantons is not Switzerland. Nothing here generalises to the other twenty-three, and the three that publish are likely the more transparent ones — so any comparison with the federal level flatters the cantons.',
    'The three registers ask different questions. Basel-Stadt records a category and a function, Basel-Landschaft a type and dates, Bern a type and a role; declarations per member are therefore not comparable across cantons, and only loosely comparable with the federal figure.',
    'Cross-level matching uses the project\'s conservative name matcher, so a body under two different spellings counts as two and every figure here is a floor.',
    'A tie at two levels is not wrongdoing and is often unavoidable — a cantonal association naturally has both cantonal and federal members. The point is that no register shows the combination.',
    'None of the cantonal registers carries a paid flag comparable with the federal one, so remuneration cannot be compared across levels.',
  ],
  sources: cantonal?.sources || [],
};
writeFileSync(`${OUT}/cantonal_findings.json`, JSON.stringify(doc, null, 1));
console.log(`cantonal: ${rows.length} declarations from ${census.length} of 26 cantons (federal register: ${federal.length})`);
for (const c of census) console.log(`  ${c.canton}  ${String(c.declarations).padStart(4)} declarations · ${String(c.members).padStart(3)} members · ${c.declarations_per_member} each`);
console.log(`\norganisations holding ties at BOTH levels: ${multiLevel.length}`);
for (const m of multiLevel.slice(0, 14)) console.log(`  ${m.cantons.join('+')}+CH · ${m.federal_members} fed / ${m.cantonal_members} cant · ${m.organisation.slice(0, 52)}`);
console.log(`organisations in several cantons: ${crossCanton.length}`);
