// Parliamentary groups (Art. 63 ParlG) read against the other registers.
//
// An intergroup is the most efficient lobbying structure the Swiss system
// offers, and it is entirely legal and entirely published. Members interested
// in a subject form a standing cross-party body; the body needs a secretariat;
// the secretariat is provided, in most cases, by the interest organisation
// whose subject the group exists to advance. That organisation then convenes
// parliamentarians on its own topic, on parliamentary premises, at no cost to
// itself beyond staff time.
//
// Nothing about that is secret. It is published monthly as a 289-page PDF that
// replaces its predecessor, which is a different thing from being visible.
//
// Three questions this file answers, all from register facts:
//   1. Who provides the secretariats, and does anyone provide several?
//   2. Do the bodies running groups ALSO hold building-access passes?
//   3. Does a group's own chair hold a paid mandate from the body running it?
import { readFileSync, writeFileSync } from 'node:fs';
import { norm, sameBody } from './lib/orgmatch.mjs';

const OUT = 'public/data';
const read = (f) => { try { return JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')); } catch { return null; } };
const reg = read('parl_groups.json');
const badges = read('badges.json');
const interests = read('person_interest.json') || [];
const politicians = read('politicians.json') || [];

const groups = (reg?.groups || []).filter((g) => g.kind === 'subject');
const bilateral = (reg?.groups || []).length - groups.length;

// --- 1. who provides the secretariats -------------------------------------
// One firm appears under several spellings in the register — "furrerhugi",
// "furrerhugi ag", and a line carrying its managing director's name — so
// grouping on the raw string split a body that runs three groups into three
// bodies running one each. Keying on the e-mail domain instead is worse: a
// dozen secretariats use free webmail, and that would have merged unrelated
// organisations into one imaginary conglomerate. So: group on a canonicalised
// name, then merge entries that additionally share a NON-free domain.
const FREEMAIL = new Set(['gmail.com', 'outlook.com', 'hotmail.com', 'bluewin.ch', 'gmx.ch', 'gmx.net',
  'gmx.de', 'yahoo.com', 'icloud.com', 'me.com', 'protonmail.com', 'proton.me', 'sunrise.ch', 'hispeed.ch']);
const canonicalHost = (h) => norm(String(h)
  .split(/\b(?:Gesch(ä|a)ftsf(ü|u)hrer(in)?|Herr|Frau|Direktor(in)?|Pr(ä|a)sident(in)?|Sekret(ä|a)r(in)?|c\/o)\b/i)[0]
  .replace(/\.(ag|sa|gmbh)\b/gi, ' ')
  .replace(/\b(AG|SA|GmbH|S(à|a)rl|Srl)\b/gi, ' '));

const byHost = new Map();
for (const g of groups) {
  const h = g.secretariat.host_organisation;
  if (!h) continue;
  const key = canonicalHost(h);
  if (!key) continue;
  if (!byHost.has(key)) byHost.set(key, { host: h, domains: new Set(), names_seen: new Set(), groups: [] });
  const e = byHost.get(key);
  e.names_seen.add(h);
  if (g.secretariat.email_domain) e.domains.add(g.secretariat.email_domain);
  if (h.length < e.host.length) e.host = h;
  e.groups.push(g.name);
}
// second pass: fold together entries sharing an identifying domain
const byDomain = new Map();
for (const [key, e] of byHost) {
  for (const d of e.domains) {
    if (FREEMAIL.has(d)) continue;
    if (!byDomain.has(d)) byDomain.set(d, []);
    byDomain.get(d).push(key);
  }
}
for (const keysSharingDomain of byDomain.values()) {
  if (keysSharingDomain.length < 2) continue;
  const [keep, ...rest] = keysSharingDomain;
  const target = byHost.get(keep);
  if (!target) continue;
  for (const k of rest) {
    const e = byHost.get(k);
    if (!e || e === target) continue;
    e.names_seen.forEach((n) => target.names_seen.add(n));
    e.domains.forEach((d) => target.domains.add(d));
    target.groups.push(...e.groups);
    if (e.host.length < target.host.length) target.host = e.host;
    byHost.delete(k);
  }
}
for (const h of byHost.values()) { h.names_seen = [...h.names_seen]; h.domain = [...h.domains][0] || null; delete h.domains; }
const multiHost = [...byHost.values()].filter((h) => h.groups.length > 1).sort((a, b) => b.groups.length - a.groups.length);
// Legal form is stated by the name itself and is a commercial-register fact:
// a company is a different kind of secretariat provider from a membership body.
// Test every spelling the register uses, not just the shortest: the display
// name "furrerhugi" carries no legal form, but the register also prints
// "furrerhugi ag" for the same body.
const COMPANY = /(\b(AG|SA|GmbH|Sàrl|Sarl|S\.A\.|Ltd|LLC|Consulting|Communications)\b|\.(ag|sa)\b)/i;
const companyHosts = [...byHost.values()].filter((h) => h.names_seen.some((n) => COMPANY.test(n)));

// --- 2. groups whose host also holds a building pass -----------------------
const badgeOrgs = [];
for (const m of badges?.members || []) {
  for (const b of m.badges || []) {
    if (b.type === 'interest_representative' && b.employer) badgeOrgs.push({ employer: b.employer, sponsor: m.member });
  }
}
const doubleAccess = [];
for (const g of groups) {
  const h = g.secretariat.host_organisation;
  if (!h) continue;
  const hits = badgeOrgs.filter((b) => sameBody(h, b.employer));
  if (!hits.length) continue;
  doubleAccess.push({
    group: g.name,
    host_organisation: h,
    group_members: g.members.length,
    building_passes: hits.map((b) => ({ organisation_on_pass: b.employer, sponsoring_member: b.sponsor })),
    sources: { groups: reg.source, passes: badges?.source },
  });
}

// --- 3. does the chair hold a paid mandate from the host? -----------------
// Both halves are printed in official registers: the chair's name in the group
// register, the paid mandate in the register of interests. The claim is the
// conjunction, and it is checkable in about a minute from two public PDFs.
const paidBy = new Map();   // normalised member name -> [interest names]
const nameOfPerson = new Map(politicians.map((p) => [p.person_number ?? p.id, p.name]));
for (const r of interests) {
  if (!r.paid) continue;
  const n = norm(r.name || nameOfPerson.get(r.person_number));
  if (!n) continue;
  if (!paidBy.has(n)) paidBy.set(n, []);
  paidBy.get(n).push({ interest: r.interest, role: r.role, person_number: r.person_number });
}
// The group register prints "Surname Forename" for members and "Forename
// Surname" for office-holders. Index both orders rather than guessing.
function lookupPaid(name) {
  const n = norm(name);
  if (paidBy.has(n)) return paidBy.get(n);
  const flipped = n.split(' ').reverse().join(' ');
  return paidBy.get(flipped) || [];
}
const chairPaidByHost = [];
for (const g of groups) {
  const h = g.secretariat.host_organisation;
  if (!h) continue;
  for (const p of g.presidents) {
    const hits = lookupPaid(p.name).filter((t) => sameBody(h, t.interest));
    for (const t of hits) {
      chairPaidByHost.push({
        group: g.name, group_members: g.members.length,
        chair: p.name, chair_role: p.role,
        host_organisation: h, declared_interest: t.interest, declared_role: t.role,
        profile_url: t.person_number ? `https://www.parlament.ch/de/biografie?CouncillorId=${t.person_number}` : null,
        sources: { group_register: reg.source, interest_register: 'https://ws.parlament.ch/odata.svc/PersonInterest' },
      });
    }
  }
}

// --- census ---------------------------------------------------------------
const seatCount = new Map();
for (const g of groups) for (const m of g.members) seatCount.set(m.name, (seatCount.get(m.name) || 0) + 1);
const sortedSeats = [...seatCount.values()].sort((a, b) => a - b);
const medianSeats = sortedSeats.length ? sortedSeats[sortedSeats.length >> 1] : null;

const doc = {
  schema: 'evidence-layer/parl-groups-findings@1',
  generated_at: new Date().toISOString(),
  register_as_of: reg?.as_of || null,
  question: 'Who provides the secretariats of Switzerland\'s parliamentary groups, and what else do those bodies hold?',
  census: {
    subject_groups: groups.length,
    bilateral_groups_excluded: bilateral,
    group_memberships: groups.reduce((s, g) => s + g.members.length, 0),
    distinct_members: seatCount.size,
    median_groups_per_member: medianSeats,
    largest_group: groups.slice().sort((a, b) => b.members.length - a.members.length)[0]
      ? { name: groups.slice().sort((a, b) => b.members.length - a.members.length)[0].name, members: Math.max(...groups.map((g) => g.members.length)) } : null,
    groups_with_an_identified_host: [...byHost.values()].reduce((s, h) => s + h.groups.length, 0),
    distinct_hosts: byHost.size,
  },
  findings: {
    secretariats_run_by_the_same_body: {
      bodies: multiHost.map((h) => ({ host: h.host, domain: h.domain, name_variants_in_the_register: h.names_seen, groups: h.groups })),
      note: 'A body providing the secretariat of several groups convenes parliamentarians on several subjects. The register states the arrangement; it says nothing about what is discussed.',
    },
    secretariats_provided_by_a_company: {
      count: companyHosts.length,
      share_of_hosted_groups: byHost.size ? +(companyHosts.reduce((s, h) => s + h.groups.length, 0) / groups.length).toFixed(3) : null,
      groups: companyHosts.map((h) => ({ host: h.host, groups: h.groups })),
      basis: 'Legal form taken from the name as printed in the register (AG, GmbH, Sàrl, SA). A company secretariat is a paid service; a membership association\'s is an in-house function. Which of the two a given firm is doing is not stated by any register and is not asserted here.',
    },
    host_also_holds_building_access: {
      count: doubleAccess.length,
      cases: doubleAccess,
      note: 'Two separate entitlements held by one organisation: providing a group\'s secretariat, and holding an Art. 69 pass to the non-public parts of the building. Both are lawful and both are published, in different places.',
    },
    chair_paid_by_the_host: {
      count: chairPaidByHost.length,
      cases: chairPaidByHost,
      standard: 'Both facts are printed in official registers — the chair in the group register, the paid mandate in the register of interests — and the conjunction is checkable from two public documents. No inference is involved and no wrongdoing is implied: chairing a group on a subject you are paid to work on is neither prohibited nor unusual.',
    },
  },
  caveats: [
    'The register is a monthly PDF that replaces its predecessor, so this is a snapshot. Historical comparison requires archived captures, which we do not yet hold for this document.',
    'The host organisation is read from the postal block under the secretariat contact. Where an entry gives only a private address, no host is recorded — 12 groups have none, and they are absent from every host-based count rather than counted as unhosted.',
    'Organisation names are matched across registers on distinctive tokens. The matcher UNDER-detects: a body appearing under an abbreviation in one register and its full legal name in another will not join, so every cross-register count here is a floor.',
    'Nothing in this file asserts that a group did anything. Membership of a parliamentary group is not a mandate, carries no vote, and commits a member to nothing.',
    'Bilateral groups organised around a country are excluded from every count, because their subject is foreign relations rather than domestic policy. The exclusion is by title and is therefore approximate.',
  ],
  sources: {
    groups: reg?.source,
    passes: badges?.source,
    interests: 'https://ws.parlament.ch/odata.svc/PersonInterest',
    legal_basis: reg?.legal_basis,
  },
};
writeFileSync(`${OUT}/group_findings.json`, JSON.stringify(doc, null, 1));
console.log(`groups: ${groups.length} subject groups · ${doc.census.group_memberships} memberships · ${doc.census.distinct_members} members · median ${medianSeats} groups each`);
console.log(`secretariats: ${byHost.size} distinct hosts · ${multiHost.length} run more than one group · ${companyHosts.length} are companies by legal form`);
console.log(`host also holds a building pass: ${doubleAccess.length} groups`);
console.log(`chair holds a paid mandate from the host: ${chairPaidByHost.length} cases`);
