// The state as a client of the people who lobby it.
//
// Every other register here asks who is paying to reach the state. This asks
// the reverse. Federal procurement records which private bodies the
// administration itself pays — CHF 29bn over three years — and which
// department pays them. It is published; it is never joined to anything.
//
// The join matters because the two relationships run in opposite directions
// through the same door. A body that advises a department and lobbies it is on
// both sides of the same file, and neither register mentions the other. That is
// not wrongdoing: expertise is bought where it exists, and the bodies that have
// it are usually the bodies with an interest. It is simply invisible.
import { readFileSync, writeFileSync } from 'node:fs';
import { sameBody, norm, keys } from './lib/orgmatch.mjs';

const OUT = 'public/data';
const read = (f) => { try { return JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')); } catch { return null; } };
const proc = read('procurement.json');
const register = read('person_interest.json') || [];
const badges = read('badges.json');
const groups = read('parl_groups.json');
const finance = read('finance_disclosures.json');
const advisory = read('advisory_bodies.json');

const contracts = proc?.contracts || [];
const CONSULTANCY = /beratung|unterst(ü|u)tzung|studie|gutachten|expertise|kommunikation|(ö|o)ffentlichkeitsarbeit/i;

// --- census ----------------------------------------------------------------
const bySupplier = new Map();
for (const c of contracts) {
  if (!c.supplier || c.supplier_withheld) continue;   // natural-person suppliers are withheld, never merged
  const k = norm(c.supplier);
  if (!k) continue;
  if (!bySupplier.has(k)) bySupplier.set(k, { supplier: c.supplier, contracts: 0, chf: 0, units: new Set(), objects: new Set(), direct_awards: 0, consultancy_chf: 0 });
  const e = bySupplier.get(k);
  e.contracts++; e.chf += c.value_chf;
  if (c.supplier.length < e.supplier.length) e.supplier = c.supplier;
  if (c.unit) e.units.add(c.unit);
  if (c.object) e.objects.add(c.object);
  if (/freih(ä|a)ndig/i.test(c.procedure || '')) e.direct_awards++;
  if (CONSULTANCY.test(c.object || '')) e.consultancy_chf += c.value_chf;
}
const procedures = {};
for (const c of contracts) procedures[c.procedure || 'unrecorded'] = (procedures[c.procedure || 'unrecorded'] || 0) + 1;
// BY COUNT AND BY VALUE. Only the count was published, one sentence after
// "CHF 29.2 billion", so a reader multiplied 57% by 29.2bn and got 16.6bn. The
// true direct-award value is 5.7bn. Direct awards are numerous and small; the
// large contracts go to open procedure. Publishing the count alone overstated
// discretionary spending by a factor of nearly three.
const isDirect = (c) => /freih(ä|a)ndig/i.test(c.procedure || '');
const totalValue = contracts.reduce((s, c) => s + c.value_chf, 0);
const directValue = contracts.filter(isDirect).reduce((s, c) => s + c.value_chf, 0);
const directShare = contracts.length ? +(contracts.filter(isDirect).length / contracts.length).toFixed(3) : null;
const directShareByValue = totalValue ? +(directValue / totalValue).toFixed(3) : null;

// --- who else is this supplier ---------------------------------------------
// 10,201 suppliers against ~1,500 register organisations is 15 million name
// comparisons, so candidates are blocked on a shared distinctive token first
// and only those pairs go through the conservative matcher.
const block = new Map();
for (const [k, e] of bySupplier) for (const t of keys(e.supplier)) {
  if (!block.has(t)) block.set(t, new Set());
  block.get(t).add(k);
}
function findSupplier(name) {
  const cand = new Set();
  for (const t of keys(name)) for (const k of block.get(t) || []) cand.add(k);
  for (const k of cand) if (sameBody(bySupplier.get(k).supplier, name)) return bySupplier.get(k);
  return null;
}

const channels = new Map();   // supplier key -> { supplier, channels:{} }
const note = (sup, channel, detail) => {
  const k = norm(sup.supplier);
  if (!channels.has(k)) channels.set(k, { supplier: sup.supplier, contracts: sup.contracts, chf: sup.chf, consultancy_chf: sup.consultancy_chf, direct_awards: sup.direct_awards, units: [...sup.units].slice(0, 6), channels: {} });
  (channels.get(k).channels[channel] ??= []).push(detail);
};

for (const r of register) {
  if (!r.paid) continue;
  const s = findSupplier(r.interest);
  if (s) note(s, 'paid_mandate', 'x');
}
for (const m of badges?.members || []) {
  for (const b of m.badges || []) {
    if (b.type !== 'interest_representative' || !b.employer) continue;
    const s = findSupplier(b.employer);
    if (s) note(s, 'building_pass', 'x');
  }
}
for (const g of (groups?.groups || []).filter((x) => x.kind === 'subject')) {
  const host = g.secretariat?.host_organisation;
  if (!host) continue;
  const s = findSupplier(host);
  if (s) note(s, 'group_secretariat', g.name);
}
const fundTotals = new Map();
for (const d of finance?.donations || []) {
  if (d.donor_type !== 'legal' || !d.donor) continue;
  fundTotals.set(d.donor.trim(), (fundTotals.get(d.donor.trim()) || 0) + (d.value_chf || 0));
}
for (const [donor, chf] of fundTotals) {
  const s = findSupplier(donor);
  if (s) note(s, 'campaign_funding', `CHF ${Math.round(chf).toLocaleString('de-CH')}`);
}
for (const b of advisory?.findings?.all_bodies || []) {
  const s = findSupplier(b.organisation);
  if (s) note(s, 'advisory_body', `${b.parliamentarians} parliamentarian${b.parliamentarians === 1 ? '' : 's'}, ${b.paid_declarations} paid`);
}

// The link supplier <-> register organisation is a NAME match (no shared identifier such as a UID is
// stated in both registers), so no member of parliament is named next to a supplier: the person
// channels are published as organisation-level counts only.
const COUNT_ONLY = { paid_mandate: ['paid mandate', 'paid mandates'], building_pass: ['building pass', 'building passes'] };
for (const e of channels.values()) {
  for (const [k, [one, many]] of Object.entries(COUNT_ONLY)) {
    if (e.channels[k]) { const n = e.channels[k].length; e.channels[k] = [`${n} ${n === 1 ? one : many}`]; }
  }
}

const joined = [...channels.values()]
  .map((x) => ({ ...x, channel_count: Object.keys(x.channels).length, channel_names: Object.keys(x.channels).sort() }))
  .sort((a, b) => b.channel_count - a.channel_count || b.chf - a.chf);

const topSuppliers = [...bySupplier.values()]
  .map((e) => ({ supplier: e.supplier, contracts: e.contracts, chf: e.chf, direct_awards: e.direct_awards, units: e.units.size }))
  .sort((a, b) => b.chf - a.chf).slice(0, 30);
const consultancy = [...bySupplier.values()].filter((e) => e.consultancy_chf > 0)
  .map((e) => ({ supplier: e.supplier, consultancy_chf: e.consultancy_chf, contracts: e.contracts }))
  .sort((a, b) => b.consultancy_chf - a.consultancy_chf).slice(0, 30);

const doc = {
  schema: 'evidence-layer/procurement-findings@1',
  generated_at: new Date().toISOString(),
  question: 'Which of the bodies that lobby the federal administration are also paid by it?',
  legal_basis: proc?.legal_basis ?? null,
  coverage: {
    ...proc?.coverage,
    suppliers_after_name_merge: bySupplier.size,
    procedures,
    direct_award_share_by_count: directShare,
    direct_award_share_by_value: directShareByValue,
    direct_award_chf: Math.round(directValue),
    consultancy_contracts: contracts.filter((c) => CONSULTANCY.test(c.object || '')).length,
    consultancy_chf: contracts.filter((c) => CONSULTANCY.test(c.object || '')).reduce((s, c) => s + c.value_chf, 0),
  },
  findings: {
    suppliers_that_also_appear_in_an_influence_register: {
      count: joined.length,
      of_suppliers: bySupplier.size,
      cases: joined.slice(0, 60),
      what_it_means: 'One organisation, two relationships with the same state, recorded in registers that do not reference each other. It is not wrongdoing and frequently not avoidable — an administration buying expertise buys it from the bodies that have it, and those are the bodies with an interest. The point is that the combination is nowhere visible.',
    },
    largest_suppliers: topSuppliers,
    largest_consultancy_suppliers: consultancy,
    direct_awards: {
      share_by_count: directShare,
      share_by_value: directShareByValue,
      chf: Math.round(directValue),
      of_chf: Math.round(totalValue),
      read_this_one: 'By VALUE. Direct awards are numerous and small; the large contracts run through open procedure. The count share is nearly three times the value share, and quoting the count next to a total spend figure overstates discretionary money by that factor.',
      note: 'A direct award ("freihändiges Verfahren") is a contract placed without competition. It is lawful within thresholds and for defined reasons. The share is published because it is the part of procurement where the choice of supplier is discretionary.',
    },
  },
  caveats: [
    'Only the central federal administration, only contracts above CHF 50,000, and only the years published as open data. Cantonal and municipal procurement — far larger in aggregate — is not covered.',
    'No member of parliament is named: the match between a supplier and a register organisation is by name, not by an identifier that both registers state, so only counts per organisation are published (paid mandates, building passes).',
    'Supplier names are matched to register organisations with the project\'s conservative matcher, so a body appearing under two different names counts as two and every joined figure is a floor.',
    'A contract value is the awarded volume, not what was paid. Late publications correct earlier figures and both are kept, deduplicated on supplier, unit, start date and value.',
    'Being paid by a department and lobbying it are both lawful. Nothing here asserts that one influenced the other, and procurement records carry no information about how a supplier was chosen beyond the procedure name.',
    'The consultancy category is read from the procurement-object label, which is coarse: it groups strategy advice with IT support and translation.',
    'The 2021 workbook does not name its year, so those contracts are dated from their start date instead.',
  ],
  sources: {
    procurement: proc?.source ?? null,
    interests: 'https://ws.parlament.ch/odata.svc/PersonInterest',
    passes: badges?.source ?? null,
    groups: groups?.source ?? null,
    finance: 'https://politikfinanzierung.efk.admin.ch',
  },
};
writeFileSync(`${OUT}/procurement_findings.json`, JSON.stringify(doc, null, 1));
console.log(`procurement: ${contracts.length} contracts · ${bySupplier.size} suppliers after merge · direct awards ${(100 * directShare).toFixed(0)}%`);
console.log(`consultancy: ${doc.coverage.consultancy_contracts} contracts · CHF ${doc.coverage.consultancy_chf.toLocaleString('de-CH')}`);
console.log(`suppliers that also appear in an influence register: ${joined.length}`);
for (const j of joined.slice(0, 16)) console.log(`  ${j.channel_count} ch · CHF ${String(j.chf).padStart(10)} · ${j.supplier.slice(0, 42).padEnd(42)} [${j.channel_names.join(',')}]`);
