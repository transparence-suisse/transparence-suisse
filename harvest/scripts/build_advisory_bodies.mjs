// The third structure: standing advisory bodies with parliamentarians on them.
//
// Swiss reporting keeps finding the same instrument. An organisation forms a
// "politischer Beirat", a "Groupe de réflexion", an "Informationsgruppe" — a
// standing consultative body — and seats sitting parliamentarians on it, often
// paid. It is not a board seat: there is no fiduciary duty, no company to run,
// frequently no defined work. What it buys is a standing relationship with
// legislators in the organisation's own policy area.
//
// Transparency International Switzerland's 2019 report names membership of
// lobbyist-orchestrated "Arbeitskreisen" and "Informationsgruppen" as one of
// the relationships the register does not capture. It captures more of them
// than that report assumed — but under no category, in free text, scattered
// across two thousand declarations, so nobody has counted them.
//
// Everything here is declared, lawful and ordinary. The finding is the census.
import { readFileSync, writeFileSync } from 'node:fs';
import { classifyBillCached } from './lib/metrics.mjs';

const OUT = 'public/data';
const read = (f) => { try { return JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')); } catch { return null; } };
const register = read('person_interest.json') || [];
const politicians = read('politicians.json') || [];
const overrides = JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8')).sectors;

// The instrument goes by many names in three languages. The pattern is
// deliberately broad and every match is published, so a reader can see exactly
// what was counted rather than trusting the word list.
const ADVISORY = /(politische[rn]? beirat|parlamentarische[rn]? beirat|\bbeirat\b|beirats|groupe de r[ée]flexion|arbeitskreis|informationsgruppe|gespr[äa]chskreis|patronatskomitee|comit[ée] de patronage|advisory board|conseil consultatif|kuratorium|denkfabrik|think ?tank)/i;

const meta = new Map(politicians.map((p) => [p.person_number, p]));
const hits = register.filter((r) => ADVISORY.test(r.interest || '') || ADVISORY.test(r.role || ''));

const byOrg = new Map();
for (const r of hits) {
  const key = String(r.interest || '').trim();
  if (!byOrg.has(key)) byOrg.set(key, { organisation: key, sector: classifyBillCached(key, overrides), members: [], paid: 0 });
  const e = byOrg.get(key);
  const p = meta.get(r.person_number);
  e.members.push({
    name: r.name || p?.full_name || null,
    party: p?.party || null,
    council: p?.council || null,
    canton: p?.canton || null,
    role: r.role || null,
    paid: !!r.paid,
    profile_url: `https://www.parlament.ch/de/biografie?CouncillorId=${r.person_number}`,
  });
  if (r.paid) e.paid++;
}

const bodies = [...byOrg.values()].map((e) => {
  const parties = [...new Set(e.members.map((m) => m.party).filter(Boolean))].sort();
  return {
    organisation: e.organisation,
    sector: e.sector,
    parliamentarians: e.members.length,
    paid_declarations: e.paid,
    parties,
    parties_represented: parties.length,
    // A body seating members of several parties is a cross-party access
    // structure. That is the design, not a deviation from it — an advisory
    // board with one party on it would be a party matter.
    cross_party: parties.length >= 2,
    members: e.members,
  };
}).sort((a, b) => b.parliamentarians - a.parliamentarians || b.paid_declarations - a.paid_declarations);

const multi = bodies.filter((b) => b.parliamentarians >= 2);
const sectors = {};
for (const b of bodies) { const k = b.sector || 'unclassified'; sectors[k] = (sectors[k] || 0) + 1; }

const doc = {
  schema: 'evidence-layer/advisory-bodies@1',
  generated_at: new Date().toISOString(),
  question: 'How many organisations maintain a standing advisory body with sitting parliamentarians on it, and how many pay for the seat?',
  why_it_matters: 'A seat on an advisory board is not a directorship. There is no company to run and often no defined work; what the organisation acquires is a standing relationship with legislators in its own policy area, and what the member acquires may be a fee. The register records these declarations in free text with no category of their own, which is why they have never been counted.',
  method: `Every declaration in the official register of interests whose organisation name or role matches ${String(ADVISORY)}. Broad by design, and every match is published so the reader can see what was counted.`,
  coverage: {
    declarations_in_the_register: register.length,
    matching_an_advisory_structure: hits.length,
    distinct_organisations: bodies.length,
    parliamentarians_involved: new Set(hits.map((r) => r.person_number)).size,
    paid_declarations: hits.filter((r) => r.paid).length,
    share_paid: hits.length ? +(hits.filter((r) => r.paid).length / hits.length).toFixed(3) : null,
    organisations_with_two_or_more: multi.length,
    by_sector: sectors,
  },
  findings: {
    bodies_with_several_parliamentarians: multi,
    cross_party_bodies: bodies.filter((b) => b.cross_party).length,
    all_bodies: bodies,
  },
  caveats: [
    'Every declaration here is lawful and was filed as the law requires. Sitting on an advisory body is not wrongdoing, and in a militia parliament an organisation seeking legislators\' expertise is unremarkable. The finding is that nobody counts them.',
    'The word list is a judgement. A body called something else — a "Forum", a "Runder Tisch", a "Fachgremium" — is missed, so the count is a floor. Every match is published so the reader can judge the rule.',
    'The register does not record what an advisory seat involves: no time commitment, no fee, no minutes. A seat that means one dinner a year and a seat that means monthly influence over an association\'s legislative strategy look identical here.',
    'The paid flag is the register\'s own. A member who is not paid may still be a member.',
    'Transparency International Switzerland reported in 2019 that memberships in informal "Arbeitskreisen" and "Informationsgruppen" are NOT captured by the register. Some plainly are. What is not captured is anything the member did not file, and that is unmeasurable by construction.',
    'Members are named because the register names them and the declaration is their own. No inference is added to it.',
  ],
  sources: { register: 'https://ws.parlament.ch/odata.svc/PersonInterest' },
};
writeFileSync(`${OUT}/advisory_bodies.json`, JSON.stringify(doc, null, 1));
console.log(`advisory bodies: ${bodies.length} organisations · ${doc.coverage.parliamentarians_involved} parliamentarians · ${doc.coverage.paid_declarations} of ${hits.length} declarations paid (${(100 * doc.coverage.share_paid).toFixed(0)}%)`);
console.log(`with two or more parliamentarians: ${multi.length} · cross-party: ${doc.findings.cross_party_bodies}`);
for (const b of multi.slice(0, 12)) console.log(`  ${b.parliamentarians} members (${b.paid_declarations} paid) · ${b.parties.join('/') || '—'} · ${b.organisation.slice(0, 56)}`);
