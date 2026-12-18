// Build the LOCAL data foundation for the app from the official parlament.ch
// OData API. Writes one JSON file per table/view the app reads into public/data/.
// Re-run on a schedule (see README) to refresh. No fabricated data: tables with
// no public source are written as empty arrays.
import { createHash } from 'node:crypto';
import { mkdirSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { unzipSync, strFromU8, gzipSync, strToU8 } from 'fflate';
import { classifyBillCached, matchParty, committeeDomain as domain } from './lib/metrics.mjs';
import { layerOf, RETIRED } from './lib/layers.mjs';

// Reviewed bill→sector overrides (covers titles the keyword heuristic misses;
// refresh with scripts/enrich_classify.mjs). Missing file → heuristic only.
const SECTOR_OVERRIDES = existsSync('scripts/data/sector_overrides.json')
  ? JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8')).sectors
  : null;

const ODATA = 'https://ws.parlament.ch/odata.svc';
const SRC = 'https://www.parlament.ch/en/services/open-data-web-services';
const OUT = 'public/data';

const det = (...p) => {
  const h = createHash('sha1').update(p.join('|')).digest('hex');
  return `${h.slice(0,8)}-${h.slice(8,12)}-4${h.slice(13,16)}-8${h.slice(17,20)}-${h.slice(20,32)}`;
};
const yr = (d) => (d && /\/Date\((-?\d+)\)/.test(d)) ? new Date(+RegExp.$1).getUTCFullYear() : null;
const iso = (d) => (d && /\/Date\((-?\d+)\)/.test(d)) ? new Date(+RegExp.$1).toISOString() : null;
const PARTY = { SVP:'SVP', SP:'SP', SPS:'SP', FDP:'FDP', 'FDP-Liberale':'FDP', LDP:'FDP', 'M-E':'Mitte', Mitte:'Mitte', CVP:'Mitte', GLP:'GLP', glp:'GLP', G:'GPS', GPS:'GPS', 'Grüne':'GPS', 'GRÜNE':'GPS', EVP:'EVP', EDU:'EDU', MCG:'MCG', Lega:'Lega', PdA:'PdA', Al:'Other' };
const party = (a) => PARTY[a] || 'Other';
const chamber = (c) => c === 'SR' ? 'Council of States' : 'National Council';

async function fetchAll(entity, { filter, select } = {}, cap = 30) {
  const params = new URLSearchParams({ $format: 'json' });
  if (filter) params.set('$filter', filter);
  if (select) params.set('$select', select);
  let url = `${ODATA}/${entity}?${params}`;
  const out = [];
  for (let i = 0; url && i < cap; i++) {
    const r = await fetch(url, { headers: { Accept: 'application/json' } });
    if (!r.ok) throw new Error(`${entity}: HTTP ${r.status}`);
    const d = (await r.json()).d;
    const rows = Array.isArray(d) ? d : d.results;
    out.push(...rows);
    url = (Array.isArray(d) ? null : d.__next) || null;
  }
  return out;
}

// Retired tables (sectors, party finance, interest groups, parties) are still computed for the counts but
// never written back into public/data: a retired file lives in harvest/retired/ (rule: layers).
const write = (name, rows) => {
  if (layerOf(`${name}.json`) !== RETIRED) writeFileSync(`${OUT}/${name}.json`, JSON.stringify(rows));
  return rows.length;
};

console.log('Fetching from parlament.ch OData …');
mkdirSync(OUT, { recursive: true });

const DE = "Language eq 'DE'";
const [members, interests, committeesRaw, memberCommittees, partiesRaw] = await Promise.all([
  fetchAll('MemberCouncil', { filter: `Active eq true and ${DE}` }),
  fetchAll('PersonInterest', { filter: DE }),
  fetchAll('Committee', { filter: DE }),
  fetchAll('MemberCommittee', { filter: DE }),
  fetchAll('Party', { filter: `EndDate eq null and ${DE}` }),
]);

const activePN = new Set(members.map((m) => m.PersonNumber));
const polId = (pn) => det('pol', pn);

// ---- politicians ----
const politicians = members.map((m) => ({
  id: polId(m.PersonNumber),
  person_number: m.PersonNumber,
  first_name: m.FirstName,
  last_name: m.LastName,
  full_name: `${m.FirstName} ${m.LastName}`,
  party: party(m.PartyAbbreviation),
  party_full: m.PartyName,
  chamber: chamber(m.CouncilAbbreviation),
  council: m.CouncilName,
  canton: m.CantonAbbreviation || m.CantonName || '',
  birth_year: yr(m.DateOfBirth),
  gender: m.GenderAsString || null,
  bio_summary: m.Mandates || null,
  parliamentary_id: `PN-${m.PersonNumber}`,
  is_active: true,
  // influence_score was removed on 2026-09-09. It was computed from mandate
  // count, paid positions and committee seats, published per named member in
  // politicians.json — the project's most-read table — and it is exactly the
  // per-person scoring this project deleted elsewhere, sitting in plain sight
  // under a neutral-sounding name. A member holding many mandates is a fact;
  // ranking members by a number we invented is a verdict.
  // group_alignment_rate, group_alignment_votes and voting_attendance were removed on 2026-12-02:
  // a per-member loyalty/attendance figure is a ranking handle on a named person (rule 1,
  // WP28 audit). The votes themselves stay (vote_records); no per-person aggregate is published.
}));

// ---- Lobbywatch: the curated lobbying graph (primary mandate/org source) ----
const LW = 'https://cms.lobbywatch.ch/de/data/interface/v1/json/table';
const LW_SRC = 'https://lobbywatch.ch';
async function lwAll(table, select) {
  const u = `${LW}/${table}/flat/list?limit=none${select ? `&select_fields=${select}` : ''}`;
  const r = await fetch(u, { headers: { Accept: 'application/json' } });
  if (!r.ok) throw new Error(`Lobbywatch ${table}: HTTP ${r.status}`);
  const d = (await r.json()).data || [];
  return Array.isArray(d) ? d : Object.values(d);
}
const [lwTies, lwOrgs, lwGroups, lwBranchen] = await Promise.all([
  lwAll('interessenbindung'),
  lwAll('organisation', 'id,name,typ,rechtsform,interessengruppe_id,ort,uid,homepage,inaktiv'),
  lwAll('interessengruppe', 'id,name,branche_id,kommission1_name'),
  lwAll('branche', 'id,name,farbcode'),
]);
const lwOrgById = new Map(lwOrgs.map((o) => [String(o.id), o]));
const lwGroupById = new Map(lwGroups.map((g) => [String(g.id), g]));
const lwBranchById = new Map(lwBranchen.map((b) => [String(b.id), b]));
const lwSectorOf = (org) => {
  const g = org && lwGroupById.get(String(org.interessengruppe_id));
  const b = g && lwBranchById.get(String(g.branche_id));
  return { sector: b?.name || g?.name || null, color: b?.farbcode || null, group: g?.name || null, committee: g?.kommission1_name || null };
};
const norm = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z]/g, '');
const polByName = new Map(politicians.map((p) => [norm(p.first_name) + norm(p.last_name), p.id]));
const lwParlKey = (t) => { const a = String(t.anzeige_name || '').split(',').map((s) => s.trim()); return norm(a[2]) + norm(a[1]); };

// ---- mandates: Lobbywatch ties (primary) for current MPs; register fallback ----
const coveredMP = new Set();
const lwMandates = [];
for (const t of lwTies) {
  if (t.aktiv === '0' || t.published === '0') continue; // skip inactive/unpublished ties
  const pid = polByName.get(lwParlKey(t));
  if (!pid) continue;                       // historical / unmatched MP
  const org = lwOrgById.get(String(t.organisation_id));
  const s = lwSectorOf(org);
  coveredMP.add(pid);
  lwMandates.push({
    id: det('lwm', t.id), politician_id: pid,
    organization_name: (org?.name || String(t.anzeige_name || '').split(',')[3] || 'Organisation').slice(0, 240),
    organization_id: org ? det('org', org.name) : null,
    role_title: t.funktion_im_gremium || t.art || 'Mitglied',
    mandate_type: 'HAS_MANDATE_IN',
    industry_sector: s.sector, sector_color: s.color, interest_group: s.group, target_committee: s.committee,
    is_paid: t.hauptberuflich === '1' ? true : null,
    org_type: org?.typ || null,
    // Org-level third-party rating, carried only to organizations.json (never published on person rows; ADR-0008)
    _lw_lobbyeinfluss: t.organisation_lobbyeinfluss || null,
    is_current: true, source_document: t.quelle_url || t.quelle || LW_SRC, source: 'Lobbywatch',
  });
}
const registerMandates = interests
  .filter((it) => activePN.has(it.PersonNumber) && (it.InterestName || it.Agency) && !coveredMP.has(polId(it.PersonNumber)))
  .map((it) => ({
    id: det('m', it.ID), politician_id: polId(it.PersonNumber),
    organization_name: (it.InterestName || it.Agency || '').slice(0, 240), organization_id: null,
    role_title: it.FunctionInAgencyText || it.InterestTypeText || 'Member', mandate_type: 'HAS_MANDATE_IN',
    industry_sector: it.OrganizationTypeText || null, sector_color: null, interest_group: null,
    is_paid: it.Paid === true || null,
    org_type: null, is_current: true, source_document: SRC, source: 'parlament.ch register',
  }));
const mandates = [...lwMandates, ...registerMandates];

// ---- committees + memberships ----
const committees = [];
const seenC = new Set();
for (const c of committeesRaw) {
  // Skip ad-hoc sub-committees named after a parliamentary business (e.g.
  // "18.4252 Po. Feri Yvonne …") — they aren't real standing committees.
  if (/^\s*\d{2}\.\d{3,4}\b/.test(String(c.CommitteeName))) continue;
  const id = det('c', c.CommitteeNumber);
  if (seenC.has(id)) continue; seenC.add(id);
  committees.push({
    id, committee_number: c.CommitteeNumber,
    abbreviation: c.Abbreviation || c.Abbreviation1 || '',
    name_de: c.CommitteeName, chamber: c.CouncilName || null,
    committee_type: c.CommitteeTypeName || null,
    policy_area: c.CommitteeTypeName || null,
    detailed_description: null, policy_focus: [],
  });
}
const cById = new Map(committees.map((c) => [c.committee_number, c.id]));
const committee_memberships = memberCommittees
  .filter((mc) => activePN.has(mc.PersonNumber) && cById.has(mc.CommitteeNumber))
  .map((mc) => ({
    id: det('cm', mc.ID),
    politician_id: polId(mc.PersonNumber),
    committee_id: cById.get(mc.CommitteeNumber),
    role: mc.CommitteeFunctionName || 'Mitglied',
    is_current: true,
  }));

// ---- parties ----
const partyMembers = {};
for (const p of politicians) partyMembers[p.party] = (partyMembers[p.party] || 0) + 1;
const political_parties = [];
const seenP = new Set();
for (const p of partiesRaw) {
  const code = party(p.PartyAbbreviation);
  if (seenP.has(code)) continue; seenP.add(code);
  political_parties.push({
    id: det('party', code), party_code: code, full_name: p.PartyName,
    ideology: null, political_position: null, description: null,
    founding_year: null, president: null,
    parliamentary_group_size: partyMembers[code] || 0, key_positions: [],
  });
}

// ---- helpers: per-politician aggregates ----
const byPol = new Map(politicians.map((p) => [p.id, { mandates: 0, paid: 0, committees: 0 }]));
for (const m of mandates) { const a = byPol.get(m.politician_id); if (a) { a.mandates++; if (m.is_paid) a.paid++; } }
for (const cm of committee_memberships) { const a = byPol.get(cm.politician_id); if (a) a.committees++; }
const polById = new Map(politicians.map((p) => [p.id, p]));
for (const p of politicians) {
  const a = byPol.get(p.id);
}

// ---- politician_influence (computed view) ----
const politician_influence = politicians.map((p) => {
  const a = byPol.get(p.id);
  return {
    id: p.id, full_name: p.full_name, party: p.party, canton: p.canton, council: p.council, declared_interests: a.mandates, paid_positions: a.paid,
    total_compensation_chf: 0, total_mandates: a.mandates, committee_positions: a.committees,
    council_weight: p.chamber === 'Council of States' ? 2 : 1,
  };
}).sort((x, y) => (y.declared_interests || 0) - (x.declared_interests || 0));

// ---- organizations + organization_influence (enriched from Lobbywatch) ----
const lwOrgByName = new Map(lwOrgs.map((o) => [o.name, o]));
const orgMap = new Map();
for (const m of mandates) {
  const key = m.organization_name;
  if (!orgMap.has(key)) orgMap.set(key, { name: key, sector: m.industry_sector, type: m.org_type, pols: new Set(), count: 0, lw_lobbyeinfluss: null });
  const o = orgMap.get(key); o.pols.add(m.politician_id); o.count++; if (!o.lw_lobbyeinfluss && m._lw_lobbyeinfluss) o.lw_lobbyeinfluss = m._lw_lobbyeinfluss;
}
const organizations = [...orgMap.values()].map((o) => {
  const lo = lwOrgByName.get(o.name);
  return {
    id: det('org', o.name), name: o.name,
    organization_type: o.type || lo?.typ || 'Organisation',
    industry_sector: o.sector || null, legal_form: lo?.rechtsform || null,
    description: null, headquarters_canton: lo?.ort || null, founded_year: null,
    revenue_range: null, website: lo?.homepage || null, uid: lo?.uid || null,
    political_relevance: o.pols.size, key_interests: [],
    lobbywatch_lobbyeinfluss: o.lw_lobbyeinfluss, // third-party (Lobbywatch) organisation-level rating; not our assessment
  };
});
const organization_influence = [...orgMap.values()]
  .map((o) => ({
    id: det('org', o.name), name: o.name, organization_type: o.type || 'Organisation',
    industry_sector: o.sector || '', politician_count: o.pols.size,
    total_connections: o.count, total_compensation_chf: 0,
  }))
  .sort((a, b) => b.politician_count - a.politician_count || b.total_connections - a.total_connections).slice(0, 100);

// ---- interest groups + sectors (Lobbywatch reference data) ----
const interest_groups = lwGroups.map((g) => ({
  id: det('ig', g.id), name: g.name, sector: lwBranchById.get(String(g.branche_id))?.name || null,
  committee: g.kommission1_name || null,
}));
const sectors = lwBranchen.map((b) => {
  const orgsInSector = organizations.filter((o) => o.industry_sector === b.name);
  return { id: det('sector', b.name), name: b.name, color: b.farbcode || '#64748b',
    organization_count: orgsInSector.length,
    politician_count: new Set(mandates.filter((m) => m.industry_sector === b.name).map((m) => m.politician_id)).size };
});

// ---- politician_risk_scores (derived: paid leadership ties as a transparency signal) ----
const politician_risk_scores = politician_influence
  .filter((p) => p.paid_positions > 0)
  .map((p) => ({
    id: p.id, full_name: p.full_name, party: p.party, canton: p.canton,
    total_conflict_flags: p.paid_positions, high_severity_flags: Math.max(0, p.paid_positions - 2),
    medium_severity_flags: Math.min(p.paid_positions, 2), paid_interests_count: p.paid_positions,
    total_compensation: 0, lobbying_meetings_count: 0,
  }))
  .sort((a, b) => b.total_conflict_flags - a.total_conflict_flags);

// ---- Voting feed: real per-member votes (current legislative period, recent slice) ----
async function fetchVoting(period, targetVotes = 1200, pageSize = 5000, maxPages = 60) {
  const base = `${ODATA}/Voting?$filter=Language eq 'DE' and IdLegislativePeriod eq ${period}&$orderby=VoteEnd desc&$format=json&$top=${pageSize}`;
  const rows = []; const votes = new Set();
  for (let i = 0; i < maxPages && votes.size < targetVotes; i++) {
    const r = await fetch(`${base}&$skip=${i * pageSize}`, { headers: { Accept: 'application/json' } });
    if (!r.ok) break;
    const d = (await r.json()).d; const page = Array.isArray(d) ? d : d.results;
    if (!page.length) break;
    for (const v of page) { rows.push(v); votes.add(v.IdVote); }
  }
  return rows;
}
const votingRaw = await fetchVoting(52);
const RES = { Ja: 'YES', Nein: 'NO', Enthaltung: 'ABSTAIN' };
const voteAgg = new Map();          // RegistrationNumber -> aggregate
const vrByPol = new Map();          // politician_id -> Map(regNr -> result)
const partyVote = new Map();        // `${party}|${regNr}` -> {yes,no}
const vote_records = [];
for (const v of votingRaw) {
  if (!activePN.has(v.PersonNumber)) continue;
  const pid = polId(v.PersonNumber); const p = polById.get(pid); if (!p) continue;
  const vid = det('v', v.RegistrationNumber); const res = RES[v.DecisionText] || 'ABSENT';
  if (!voteAgg.has(v.RegistrationNumber)) voteAgg.set(v.RegistrationNumber, {
    id: vid, vote_id: String(v.RegistrationNumber),
    title_de: v.BusinessTitle || v.BillTitle || v.Subject || 'Vote',
    vote_date: iso(v.VoteEnd), policy_area: v.Subject || '', yes: 0, no: 0, parties: new Set(),
  });
  const agg = voteAgg.get(v.RegistrationNumber);
  if (res === 'YES') agg.yes++; else if (res === 'NO') agg.no++;
  agg.parties.add(p.party);
  if (res !== 'ABSENT') {
    vote_records.push({ id: `${pid}-${vid}`, parliamentary_vote_id: vid, politician_id: pid, vote_result: res, created_at: agg.vote_date });
    if (!vrByPol.has(pid)) vrByPol.set(pid, new Map());
    vrByPol.get(pid).set(v.RegistrationNumber, res);
    if (res === 'YES' || res === 'NO') {
      const k = `${p.party}|${v.RegistrationNumber}`;
      if (!partyVote.has(k)) partyVote.set(k, { yes: 0, no: 0 });
      partyVote.get(k)[res === 'YES' ? 'yes' : 'no']++;
    }
  }
}
const parliamentary_votes = [...voteAgg.values()].map((a) => ({
  id: a.id, vote_id: a.vote_id, title_de: a.title_de, vote_date: a.vote_date,
  policy_area: a.policy_area, result: a.yes >= a.no ? 'Angenommen' : 'Abgelehnt',
  yes_count: a.yes, no_count: a.no,
})).sort((x, y) => String(y.vote_date).localeCompare(String(x.vote_date)));

// party loyalty + voting anomalies (deviations from party majority)
const voting_anomalies = [];
const alignOf = new Map();   // internal only, never written to public/data
for (const [pid, vm] of vrByPol) {
  const p = polById.get(pid); let aligned = 0, total = 0;
  for (const [regNr, res] of vm) {
    if (res !== 'YES' && res !== 'NO') continue;
    const c = partyVote.get(`${p.party}|${regNr}`); if (!c) continue;
    const maj = c.yes >= c.no ? 'YES' : 'NO'; total++;
    if (res === maj) aligned++;
    else if (voting_anomalies.length < 300 && Math.max(c.yes, c.no) >= 3) {
      const vid = det('v', regNr); const agg = voteAgg.get(regNr);
      voting_anomalies.push({ id: `${pid}-${regNr}`, politician_id: pid, anomaly_type: 'party_defection',
        severity: 2, expected_vote: maj, actual_vote: res, confidence_score: 0.9, created_at: agg?.vote_date });
    }
  }
  alignOf.set(pid, total ? Math.round((aligned / total) * 100) : null);
}

// ---- cross-period history: per-current-MP loyalty & activity in the PREVIOUS period ----
// (full ex-MP history across all periods is a DB-scale problem; this covers the
//  sitting members' multi-term record, which is what the tool is about.)
function loyaltyForPeriod(rows) {
  const vr = new Map(); const pv = new Map();
  for (const v of rows) {
    if (!activePN.has(v.PersonNumber)) continue;
    const pid = polId(v.PersonNumber); const p = polById.get(pid); if (!p) continue;
    const res = RES[v.DecisionText]; if (res !== 'YES' && res !== 'NO') continue;
    if (!vr.has(pid)) vr.set(pid, new Map());
    vr.get(pid).set(v.RegistrationNumber, res);
    const k = `${p.party}|${v.RegistrationNumber}`;
    if (!pv.has(k)) pv.set(k, { yes: 0, no: 0 });
    pv.get(k)[res === 'YES' ? 'yes' : 'no']++;
  }
  const out = new Map();
  for (const [pid, m] of vr) {
    const p = polById.get(pid); let aligned = 0, total = 0;
    for (const [regNr, res] of m) {
      const c = pv.get(`${p.party}|${regNr}`); if (!c) continue;
      const maj = c.yes >= c.no ? 'YES' : 'NO'; total++; if (res === maj) aligned++;
    }
    out.set(pid, { votes: m.size, loyalty: total ? Math.round((aligned / total) * 100) : null });
  }
  return out;
}
const prevVoting = await fetchVoting(51, 600, 5000, 30);
const prev = loyaltyForPeriod(prevVoting);
const mp_voting_history = politicians.map((p) => {
  const periods = [];
  const p51 = prev.get(p.id);
  if (p51 && p51.votes >= 10) periods.push({ period: '2019–2023 (51st)', votes: p51.votes, loyalty: p51.loyalty });
  const cur = vrByPol.get(p.id);
  if (cur) periods.push({ period: '2023– (52nd)', votes: cur.size, loyalty: alignOf.get(p.id) ?? null });
  return { politician_id: p.id, full_name: p.full_name, party: p.party, periods };
}).filter((h) => h.periods.length > 0);

// ---- co-voting network: links + hubs from real votes ----
const voterIds = [...vrByPol.keys()];
let allLinks = [];
for (let i = 0; i < voterIds.length; i++) for (let j = i + 1; j < voterIds.length; j++) {
  const A = vrByPol.get(voterIds[i]), B = vrByPol.get(voterIds[j]);
  const [small, big] = A.size < B.size ? [A, B] : [B, A];
  let together = 0, aligned = 0;
  for (const [regNr, ra] of small) {
    const rb = big.get(regNr);
    if ((ra === 'YES' || ra === 'NO') && (rb === 'YES' || rb === 'NO')) { together++; if (ra === rb) aligned++; }
  }
  if (together >= 30) {
    const pa = polById.get(voterIds[i]), pb = polById.get(voterIds[j]);
    allLinks.push({ politician_1: voterIds[i], politician_2: voterIds[j], votes_together: together,
      aligned_votes: aligned, alignment_percentage: Math.round((aligned / together) * 1000) / 10,
      politician_1_party: [pa?.party], politician_2_party: [pb?.party] });
  }
}
// keep the strongest signals (high agreement or high opposition) to bound size
const politician_network_links = allLinks
  .filter((l) => l.alignment_percentage >= 75 || l.alignment_percentage <= 30)
  .sort((a, b) => b.votes_together - a.votes_together).slice(0, 5000);
const linkCount = new Map();
for (const l of politician_network_links) { linkCount.set(l.politician_1, (linkCount.get(l.politician_1) || 0) + 1); linkCount.set(l.politician_2, (linkCount.get(l.politician_2) || 0) + 1); }
const network_influence_hubs = politicians.map((p) => {
  const a = byPol.get(p.id);
  return {
    id: p.id, full_name: p.full_name, party: p.party, network_connections: linkCount.get(p.id) || 0,
    avg_alignment: alignOf.get(p.id) ?? 0, lobbying_contacts: a.mandates,
    committee_membership_count: a.committees,
    hub_type: a.committees >= 3 ? 'Committee hub' : (a.mandates >= 5 ? 'Lobby hub' : 'Member'),
  };
}).sort((a, b) => b.network_connections - a.network_connections).slice(0, 60);

// ---- political_coalitions (by party group) ----
const political_coalitions = political_parties.map((pp) => {
  const mem = politician_influence.filter((p) => p.party === pp.party_code);
  const avg = 0;   // influence_score removed; the coalition table no longer averages one
  return {
    coalition_name: `${pp.party_code} — ${pp.full_name}`, member_count: mem.length,
    avg_influence: Math.round(avg * 10) / 10,
    leadership_positions: 'n/a', committee_positions: mem.reduce((s, p) => s + p.committee_positions, 0),
    avg_compensation: 0,
  };
}).filter((c) => c.member_count > 0).sort((a, b) => b.member_count - a.member_count);

// ---- policy_timeline (real tallies from the Voting feed) ----
const policy_timeline = [...voteAgg.values()].map((a) => ({
  vote_date: a.vote_date, bill_title: a.title_de, policy_area: a.policy_area,
  outcome: a.yes >= a.no ? 'Angenommen' : 'Abgelehnt', votes_cast: a.yes + a.no,
  yes_votes: a.yes, no_votes: a.no, parties_involved: [...a.parties],
  support_percentage: a.yes + a.no ? Math.round((a.yes / (a.yes + a.no)) * 100) : 0,
})).sort((x, y) => String(y.vote_date).localeCompare(String(x.vote_date)));

// ---- activity_log from most-recently-modified interests (real events) ----
const activity_log = interests.filter((it) => activePN.has(it.PersonNumber) && it.Modified)
  .sort((a, b) => String(b.Modified).localeCompare(String(a.Modified))).slice(0, 60)
  .map((it) => ({
    id: det('act', it.ID), event_type: 'interest_declared', politician_id: polId(it.PersonNumber),
    impact_score: it.Paid ? 3 : 1, event_data: { organization: it.InterestName || it.Agency, role: it.FunctionInAgencyText },
    created_at: iso(it.Modified),
  }));

// ---- cross-source insights (beyond Lobbywatch): committee capture, sector→committee flow, structural conflicts ----
const committeesByDomain = new Map();
for (const c of committees) {
  const d = domain(c.name_de); if (!d) continue;
  if (!committeesByDomain.has(d)) committeesByDomain.set(d, { domain: d, name: c.name_de.replace(/\s*(Nationalrat|Ständerat)\s*$/, '').trim(), abbrev: (c.abbreviation || '').replace(/-[NS]$/, '') });
}
const cidToDomain = new Map(committees.map((c) => [c.id, domain(c.name_de)]));
const membersByDomain = new Map();
for (const cm of committee_memberships) {
  const d = cidToDomain.get(cm.committee_id); if (!d) continue;
  if (!membersByDomain.has(d)) membersByDomain.set(d, new Set());
  membersByDomain.get(d).add(cm.politician_id);
}
const tiesByDomain = new Map();
for (const m of mandates) {
  if (!m.target_committee) continue;
  const d = domain(m.target_committee); if (!committeesByDomain.has(d)) continue;
  if (!tiesByDomain.has(d)) tiesByDomain.set(d, []);
  tiesByDomain.get(d).push(m);
}
const captured_committees = [...committeesByDomain.values()].map((cd) => {
  const members = membersByDomain.get(cd.domain) || new Set();
  const ties = tiesByDomain.get(cd.domain) || [];
  const tiedMembers = new Set(ties.filter((t) => members.has(t.politician_id)).map((t) => t.politician_id));
  const paidConflicts = ties.filter((t) => members.has(t.politician_id) && t.is_paid).length;
  const weighted = ties.reduce((s, t) => members.has(t.politician_id) ? s + 1 : s, 0);
  const sc = {}; for (const t of ties) if (t.industry_sector) sc[t.industry_sector] = (sc[t.industry_sector] || 0) + 1;
  return { domain: cd.domain, name: cd.name, abbreviation: cd.abbrev, member_count: members.size,
    ties_targeting: ties.length, members_with_relevant_ties: tiedMembers.size, paid_conflicts: paidConflicts,
    capture_score: weighted, top_sectors: Object.entries(sc).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([s]) => s) };
}).filter((c) => c.member_count > 0).sort((a, b) => b.capture_score - a.capture_score);

const flowMap = new Map();
for (const [d, ties] of tiesByDomain) {
  const cname = committeesByDomain.get(d)?.abbrev || committeesByDomain.get(d)?.name || d;
  for (const t of ties) { if (!t.industry_sector) continue; const k = `${t.industry_sector}|||${cname}`; flowMap.set(k, (flowMap.get(k) || 0) + 1); }
}
const sector_committee_flow = [...flowMap.entries()].map(([k, v]) => { const [sector, committee] = k.split('|||'); return { sector, committee, value: v }; })
  .filter((f) => f.value >= 2).sort((a, b) => b.value - a.value);

const committee_conflicts = [];
for (const [d, ties] of tiesByDomain) {
  const members = membersByDomain.get(d) || new Set();
  const cname = committeesByDomain.get(d)?.name || d;
  for (const t of ties) {
    if (!members.has(t.politician_id)) continue;
    const p = polById.get(t.politician_id); if (!p) continue;
    committee_conflicts.push({ id: `${t.politician_id}-${t.id}`, politician_id: t.politician_id, politician_name: p.full_name,
      party: p.party, committee: cname, organization: t.organization_name, role: t.role_title, sector: t.industry_sector,
      is_paid: !!t.is_paid, severity: t.is_paid ? 3 : 2 });
  }
}
committee_conflicts.sort((a, b) => b.severity - a.severity);

// ---- tie↔vote: do paid lobby-tied MPs vote as a bloc on their sector's bills? ----
const tiedBySector = new Map();
for (const m of mandates) { if (!m.is_paid || !m.industry_sector) continue; if (!tiedBySector.has(m.industry_sector)) tiedBySector.set(m.industry_sector, new Set()); tiedBySector.get(m.industry_sector).add(m.politician_id); }
const votesBySector = new Map();
for (const [regNr, agg] of voteAgg) { const sec = classifyBillCached(agg.title_de, SECTOR_OVERRIDES); if (!sec) continue; if (!votesBySector.has(sec)) votesBySector.set(sec, []); votesBySector.get(sec).push(regNr); }
const tie_vote_correlation = [];
for (const [sec, regNrs] of votesBySector) {
  const tied = tiedBySector.get(sec); if (!tied || tied.size < 3 || regNrs.length < 3) continue;
  let chamberSum = 0, tiedSum = 0, n = 0;
  for (const regNr of regNrs) {
    const agg = voteAgg.get(regNr); const ct = agg.yes + agg.no; if (ct < 5) continue;
    let ty = 0, tn = 0; for (const pid of tied) { const r = vrByPol.get(pid)?.get(regNr); if (r === 'YES') ty++; else if (r === 'NO') tn++; }
    const tt = ty + tn; if (tt < 3) continue;
    chamberSum += Math.max(agg.yes, agg.no) / ct; tiedSum += Math.max(ty, tn) / tt; n++;
  }
  if (n >= 3) tie_vote_correlation.push({
    sector: sec, bills: n, tied_mps: tied.size,
    tied_cohesion: Math.round((tiedSum / n) * 100), chamber_cohesion: Math.round((chamberSum / n) * 100),
    bloc_index: Math.round(((tiedSum / n) / (chamberSum / n)) * 100) / 100,
  });
}
tie_vote_correlation.sort((a, b) => b.bloc_index - a.bloc_index);

// ---- EFK party-finance transparency register (official disclosures) ----
let party_finance = [];
try {
  const UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36';
  const EFK = 'https://politikfinanzierung.efk.admin.ch';
  const efkRes = await fetch(`${EFK}/api/frontend/v1/de/party_financings`, { headers: { 'User-Agent': UA, Accept: 'application/json' } });
  if (efkRes.ok) {
    const roots = (await efkRes.json())?.data?.tree_roots || [];
    // The annual-income disclosure is a standardized XLSX; cell E2 is total income
    // (verified consistent across parties; D2 is a constant form id). Extract it.
    const incomeOf = async (downloadPath) => {
      try {
        const r = await fetch(EFK + downloadPath, { headers: { 'User-Agent': UA } });
        if (!r.ok) return null;
        const files = unzipSync(new Uint8Array(await r.arrayBuffer()));
        const xml = strFromU8(files['xl/worksheets/sheet1.xml']);
        const m = /<c r="E2"[^>]*><v>([\d.]+)<\/v>/.exec(xml);
        return m ? Math.round(parseFloat(m[1])) : null;
      } catch { return null; }
    };
    for (const root of roots) for (const actor of root.children || []) {
      const forms = (actor.children || []).map((f) => ({ type: f.label, url: f.download_path ? EFK + f.download_path : null, path: f.download_path }));
      const incomeForm = (actor.children || []).find((f) => /Einnahmen/i.test(f.label) && f.download_path);
      party_finance.push({
        year: root.label, party_label: actor.label, party_code: matchParty(actor.label),
        total_income_chf: incomeForm ? await incomeOf(incomeForm.download_path) : null,
        forms: forms.map(({ type, url }) => ({ type, url })),
        source: EFK,
      });
    }
  }
} catch (e) { console.error('EFK fetch failed:', e.message); }

// Sanity guard: if an upstream source partially failed or changed shape, the core
// datasets collapse — abort WITHOUT writing so the weekly action can't commit (and
// ship) degraded data. A hard failure exits non-zero before any write happens.
const MINS = { politicians: 200, mandates: 4000, committees: 100, committee_memberships: 600, parliamentary_votes: 200, organizations: 1000 };
for (const [name, arr] of Object.entries({ politicians, mandates, committees, committee_memberships, parliamentary_votes, organizations })) {
  const n = arr?.length || 0;
  if (n < MINS[name]) throw new Error(`Sanity guard failed: ${name} has ${n} rows (< ${MINS[name]}). Aborting without writing to avoid shipping degraded data.`);
}

const counts = {
  politicians: write('politicians', politicians),
  mandates: write('mandates', mandates.map(({ _lw_lobbyeinfluss, ...m }) => m)), // org-level Lobbywatch rating lives on organizations.json only
  committees: write('committees', committees),
  committee_memberships: write('committee_memberships', committee_memberships),
  political_parties: write('political_parties', political_parties),
  organizations: write('organizations', organizations),
  // NOT PUBLISHED (removed 2026-09-09, second pass). Everything in this group
  // either attached a score or a verdict to a named individual, or rested on
  // the vote analysis this project retracted:
  //
  //   politician_influence      per-MP "influence_score" — the thing
  //                             politician_risk_scores was deleted for, under
  //                             a milder name
  //   network_influence_hubs    named MPs labelled "Lobby hub"
  //   politician_network_links  5,000 pairwise vote-alignment edges; 97.9% of
  //                             Swiss votes are party, so this measured party
  //   voting_anomalies          named MPs with an "anomaly_type" and a
  //                             "severity", from the same null
  //   captured_committees       a "capture_score" and "paid_conflicts" per
  //                             committee — verdict words, and the numbers
  //                             said 38 of 38 members held relevant ties
  //   lobbying_influence        "total_meetings" and "unique_politicians_
  //                             contacted" — no Swiss register records
  //                             meetings, so the field had no source at all
  //   organization_influence    the table lobbying_influence was derived from
  //   activity_log              per-politician events with an "impact_score",
  //                             timestamped from the register's re-publication
  //                             schedule rather than from anything that happened
  //   policy_timeline           "vote_date" was the scrape timestamp
  //   mp_voting_history         per-person vote history, superseded by the
  //                             complete matrix and unused by any script
  //   sector_committee_flow     an undocumented "value" per sector-committee
  //   politician_voting_predictions / voting_pattern_clusters / alerts /
  //   campaign_finance_summary  always empty; campaign finance is now harvested
  //                             for real from the Audit Office register
  //
  // They appeared in no manifest and were covered by no test, which is how they
  // survived the pivot. The lesson is in the tests now: a file carrying a
  // per-person score fails the build.
  parliamentary_votes: write('parliamentary_votes', parliamentary_votes),
  interest_groups: write('interest_groups', interest_groups),
  sectors: write('sectors', sectors),
  party_finance: write('party_finance', party_finance),
  // Real per-member votes — ship each MP's most-recent 40 records (so every member,
  // incl. Council of States, has a voting history); network/loyalty are precomputed
  // above over the full slice. Keeps the bundle + git history lean.
  vote_records: write('vote_records', (() => {
    const byMp = new Map();
    for (const r of vote_records) { if (!byMp.has(r.politician_id)) byMp.set(r.politician_id, []); byMp.get(r.politician_id).push(r); }
    const out = [];
    for (const recs of byMp.values()) {
      recs.sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
      out.push(...recs.slice(0, 40));
    }
    return out;
  })()),
};
// Full vote matrix — the downloadable data package (researchers reproduce the
// findings from this). The committed vote_records.json above is a 40-per-MP slice
// to keep the app bundle lean; this is the complete current-period matrix, gzipped
// CSV to stay light in git. Cells are ids/enums/ISO dates — no comma escaping needed.
const VR_COLS = ['id', 'politician_id', 'parliamentary_vote_id', 'vote_result', 'created_at'];
const vrCsv = [VR_COLS.join(','), ...vote_records.map((r) => VR_COLS.map((c) => r[c]).join(','))].join('\n');
writeFileSync(`${OUT}/vote_records_full.csv.gz`, gzipSync(strToU8(vrCsv)));
counts.vote_records_full = vote_records.length;

writeFileSync(`${OUT}/_meta.json`, JSON.stringify({ generated_at: new Date().toISOString(), source: SRC, counts }, null, 2));
console.log(JSON.stringify(counts, null, 2));
