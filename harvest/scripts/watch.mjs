// The heartbeat: one pass over every acquisition layer, reporting what changed.
//
// A watchdog that recomputes a static picture is a museum. What makes scrutiny
// bite is that it is routine, timely and personal — so the unit here is not a
// finding but a CHANGE, with a date attached. Timing is frequently the whole
// story: a mandate declared shortly before the committee handling that
// company's business takes it up is a question worth asking, and nobody in
// Switzerland publishes these diffs.
//
// State lives in db/watch-state.json. The first run establishes a baseline and
// reports nothing; every later run reports differences against it.
//
// 2026-12-01: pass holders are withheld (ADR-0008), so passes are keyed by
// member|type|employer|ordinal-within-member instead of by holder name. The first
// run after this change therefore reports every pass as added/removed once; delete
// db/watch-state.json to re-baseline.
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { orgOnly } from './lib/alerts.mjs';
// groups in a stored state may carry a secretariat parsed as contact data; it is dropped, never shown
const hostOnly = (g) => g && ({ ...g, host: orgOnly(g.host) });

const STATE = 'db/watch-state.json';
mkdirSync('db', { recursive: true });
const prev = existsSync(STATE) ? JSON.parse(readFileSync(STATE, 'utf8')) : null;
const read = (f) => (existsSync(f) ? JSON.parse(readFileSync(f, 'utf8')) : null);

// ---- current state of each layer ---------------------------------------
const register = read('public/data/person_interest.json') || [];
const badges = read('public/data/badges.json');
const cons = read('public/data/consultations.json') || [];
const groups = read('public/data/parl_groups.json');
const occupations = read('public/data/occupations.json') || [];
const pre = read('public/data/preconsultations.json') || [];
// Organisations that prior journalism already placed inside a lobbying
// structure. Rediscovering them every run is wasted work; what is worth a
// notification is one of them turning up somewhere it was not before.
const precedent = read('public/data/precedent.json');

const regKey = (r) => `${r.person_number}|${r.interest}|${r.role}`;
// Holders are withheld (null), so a pass is keyed by member|type|employer|ordinal within that member.
const badgeKey = (m, b, i) => `${m.member}|${b.type}|${b.employer ?? ''}|${i}`;
const occKey = (o) => `${o.person_number}|${o.occupation}|${o.employer ?? ''}`;

// The committee layer is watched as a rolling window rather than in full: a
// diff over 35,000 historical sittings would report the archive, not the news.
// What is worth a notification is what a committee took up recently.
const WINDOW_DAYS = 120;
const since = new Date(Date.now() - WINDOW_DAYS * 86400000).toISOString().slice(0, 10);
const recentSittings = pre.filter((r) => r.date >= since && r.committee);

const now = {
  captured_at: new Date().toISOString(),
  register: Object.fromEntries(register.map((r) => [regKey(r), { name: r.name, interest: r.interest, role: r.role, paid: r.paid }])),
  badges: badges ? Object.fromEntries(badges.members.flatMap((m) => m.badges.map((b, i) => [badgeKey(m, b, i), { member: m.member, faction: m.faction, holder: b.holder, employer: b.employer, type: b.type }]))) : {},
  consultations: Object.fromEntries(cons.map((c) => [c.uri, { title: c.title_de, start: c.start, end: c.end, status: c.status }])),
  // Groups are keyed by name + host, so a change of secretariat provider shows
  // up as a change rather than as a silent substitution.
  groups: groups ? Object.fromEntries((groups.groups || []).map((g) => [g.name, {
    name: g.name, kind: g.kind, host: orgOnly(g.secretariat?.host_organisation),
    domain: g.secretariat?.email_domain || null, members: g.members.length,
    chairs: g.presidents.map((p) => p.name).sort().join('; '),
  }])) : {},
  occupations: Object.fromEntries(occupations.map((o) => [occKey(o), { person_number: o.person_number, occupation: o.occupation, employer: o.employer, start: o.start, end: o.end }])),
  committee_business: Object.fromEntries(recentSittings.map((r) => [`${r.business}|${r.committee}|${r.date}`, { business: r.business_short, title: r.title, committee: r.committee, date: r.date }])),
  watchlist: Object.fromEntries((precedent?.findings?.watchlist || []).map((w) => [w.organisation, { organisation: w.organisation, appears_as: [...w.currently_appears_as].sort().join(', ') }])),
};

// ---- diff ---------------------------------------------------------------
const noHolder = ({ holder, ...rest }) => rest;

function diff(before, after) {
  const added = [], removed = [], changed = [];
  for (const [k, v] of Object.entries(after)) {
    if (!(k in before)) added.push(v);
    else if (JSON.stringify(before[k]) !== JSON.stringify(v)) changed.push({ from: before[k], to: v });
  }
  for (const [k, v] of Object.entries(before)) if (!(k in after)) removed.push(v);
  return { added, removed, changed };
}

let digest;
if (!prev) {
  digest = {
    first_run: true,
    note: 'Baseline established. This run reports nothing by design; differences are reported from the next run onward.',
    baseline_sizes: {
      register: register.length, badges: Object.keys(now.badges).length, consultations: cons.length,
      groups: Object.keys(now.groups).length, occupations: occupations.length,
      committee_business_in_window: Object.keys(now.committee_business).length,
      watchlist_organisations: Object.keys(now.watchlist).length,
    },
  };
} else {
  const r = diff(prev.register || {}, now.register);
  const b = diff(prev.badges || {}, now.badges);
  const c = diff(prev.consultations || {}, now.consultations);
  const g = diff(prev.groups || {}, now.groups);
  const o = diff(prev.occupations || {}, now.occupations);
  const cb = diff(prev.committee_business || {}, now.committee_business);
  const wl = diff(prev.watchlist || {}, now.watchlist);
  digest = {
    first_run: false,
    since: prev.captured_at,
    interest_register: {
      declarations_added: r.added, declarations_removed: r.removed, declarations_changed: r.changed,
      newly_paid: r.changed.filter((x) => !x.from.paid && x.to.paid),
    },
    // Pass holders are never published (ADR-0008 addendum): the diff keeps them in the
    // private state file so a change is detected, but the digest names only member + organisation.
    building_access: { passes_added: b.added.map(noHolder), passes_removed: b.removed.map(noHolder), passes_changed: b.changed.map((x) => ({ from: noHolder(x.from), to: noHolder(x.to) })) },
    consultations: { opened: c.added, changed: c.changed },
    parliamentary_groups: {
      constituted: g.added.map(hostOnly), dissolved_or_renamed: g.removed.map(hostOnly),
      changed: g.changed.map((x) => ({ from: hostOnly(x.from), to: hostOnly(x.to) })),
      // The one change in this layer that is worth a look on its own: the body
      // providing a group's secretariat is who convenes parliamentarians on
      // that subject, and it is replaced without announcement.
      // a host stored as contact data in an older state is unknown, not a change
      secretariat_changed_hands: g.changed.map((x) => ({ from: hostOnly(x.from), to: hostOnly(x.to) })).filter((x) => x.from.host && x.to.host && x.from.host !== x.to.host),
    },
    occupations: { added: o.added, removed: o.removed, changed: o.changed },
    watchlist: {
      // The single most useful line in this digest: a body prior reporting
      // already documented has appeared in a register it was not in before.
      newly_visible_somewhere: wl.changed.filter((x) => x.to.appears_as && x.to.appears_as !== x.from.appears_as),
      added: wl.added, removed: wl.removed,
      note: 'Organisations carried over from documented cases (scripts/data/known_cases.json). Appearing here is not an allegation; several are cited as examples of ordinary, lawful structures.',
    },
    committee_business: {
      window_days: WINDOW_DAYS,
      newly_recorded: cb.added,
      note: 'Business a committee took up that was not in the previous snapshot. The register is retrospective, so this reports what has been minuted, never what is scheduled.',
    },
  };
}

writeFileSync('public/data/watch_digest.json', JSON.stringify({
  schema: 'evidence-layer/watch@1',
  generated_at: new Date().toISOString(),
  what_this_is: 'Changes across the public influence registers since the previous run: interest declarations, parliamentary building passes, consultations opened, parliamentary groups and their secretariats, declared occupations, and business newly minuted in committee.',
  sources: {
    interest_register: 'https://ws.parlament.ch/odata.svc/PersonInterest',
    watchlist: 'scripts/data/known_cases.json (documented cases, with citations)',
    building_access: 'https://www.parlament.ch/centers/documents/de/zutrittsberechtigte-nr.pdf',
    consultations: 'https://fedlex.data.admin.ch/sparqlendpoint',
    parliamentary_groups: 'https://www.parlament.ch/centers/documents/de/gruppen-der-bundesversammlung.pdf',
    occupations: 'https://ws.parlament.ch/odata.svc/PersonOccupation',
    committee_business: 'https://ws.parlament.ch/odata.svc/Preconsultation',
  },
  ethics: {
    not_an_accusation: true,
    framing: 'Declaring an interest, sponsoring a pass and opening a consultation are all ordinary, lawful acts. A change is a prompt for a question, never a finding against anyone.',
  },
  caveats: [
    'A change appears when the SOURCE was updated, which is not necessarily when the underlying fact changed — registers are corrected and backfilled.',
    'Free-text fields differ in spelling between versions, so a re-worded entry can appear as one removal plus one addition.',
    'The interest register\'s own Modified timestamp is NOT a declaration date: every row carries one inside the current year, spread over forty days with 614 on a single day, which is a re-publication schedule. Timing in this file comes from comparing snapshots forward, never from that field.',
    'The committee layer is a rolling window of what has been MINUTED, not a calendar. The source publishes no forward-dated sittings, so nothing here anticipates what a committee is about to take up.',
    'The group register is a monthly PDF, so a group appearing or disappearing may be a publication artefact rather than a constitution or dissolution.',
  ],
  digest,
}, null, 1));
writeFileSync(STATE, JSON.stringify(now));

if (digest.first_run) {
  console.log('watch: baseline established');
  console.log(`  register ${digest.baseline_sizes.register} · passes ${digest.baseline_sizes.badges} · consultations ${digest.baseline_sizes.consultations}`);
} else {
  const d = digest;
  console.log(`watch: changes since ${d.since.slice(0, 10)}`);
  console.log(`  interest register: +${d.interest_register.declarations_added.length} -${d.interest_register.declarations_removed.length} ~${d.interest_register.declarations_changed.length} (newly paid: ${d.interest_register.newly_paid.length})`);
  console.log(`  building access  : +${d.building_access.passes_added.length} -${d.building_access.passes_removed.length} ~${d.building_access.passes_changed.length}`);
  console.log(`  consultations    : ${d.consultations.opened.length} opened`);
  for (const x of d.interest_register.declarations_added.slice(0, 8)) console.log(`    + ${x.name}: ${String(x.interest).slice(0, 56)}${x.paid ? ' [PAID]' : ''}`);
  for (const x of d.building_access.passes_added.slice(0, 8)) console.log(`    + pass: ${x.member} → ${String(x.employer ?? x.type).slice(0, 46)}`);
  console.log(`  parl. groups     : +${d.parliamentary_groups.constituted.length} -${d.parliamentary_groups.dissolved_or_renamed.length} ~${d.parliamentary_groups.changed.length} (secretariat changed hands: ${d.parliamentary_groups.secretariat_changed_hands.length})`);
  for (const x of d.parliamentary_groups.secretariat_changed_hands.slice(0, 6)) console.log(`    ! ${x.to.name}: ${String(x.from.host).slice(0, 34)} → ${String(x.to.host).slice(0, 34)}`);
  console.log(`  occupations      : +${d.occupations.added.length} -${d.occupations.removed.length} ~${d.occupations.changed.length}`);
  console.log(`  committee business: ${d.committee_business.newly_recorded.length} newly minuted in the last ${d.committee_business.window_days} days`);
  console.log(`  watchlist        : ${d.watchlist.newly_visible_somewhere.length} documented organisations appear somewhere new`);
  for (const x of d.watchlist.newly_visible_somewhere.slice(0, 6)) console.log(`    ! ${x.to.organisation}: ${x.from.appears_as || '(nowhere)'} → ${x.to.appears_as}`);
}
