// How many ways into federal policy does one organisation hold?
//
// Switzerland has no lobbyist register, so there is no single list of who has
// access. What exists is five separate entitlements, each recorded in its own
// register, none of which references any other:
//
//   1. PAY      — a paid mandate held by a sitting parliamentarian
//   2. ACCESS   — an Art. 69 pass to the non-public parts of the building
//   3. CONVENE  — the secretariat of an Art. 63 parliamentary group
//   4. INVITED  — a standing place on consultation addressee lists
//   5. ANSWERED — a submission the administration argues with in its report
//   6. FUND     — a disclosed contribution to a party or a campaign, above the
//                 statutory threshold, in the Audit Office register
//
// Each is lawful, ordinary and published. What is not published anywhere is
// how many of them a single body holds at once, because no register joins to
// another. That number is the closest thing to a measure of structural access
// that Swiss public data supports, and it is what this file computes.
//
// It is a count of CHANNELS, not of influence. A body holding four of them has
// four lawful routes into the process; whether it uses them, and to what
// effect, is not measurable from any register and is not claimed here.
import { readFileSync, writeFileSync } from 'node:fs';
import { sameBody, norm } from './lib/orgmatch.mjs';

const OUT = 'public/data';
const read = (f) => { try { return JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')); } catch { return null; } };
const interests = read('person_interest.json') || [];
const badges = read('badges.json');
const groups = read('parl_groups.json');
const invited = read('participation.json');
const engagement = read('engagement.json');
const finance = read('finance_disclosures.json');

// --- gather each channel's organisations, with what the register says --------
const channels = {
  pay: new Map(), access: new Map(), convene: new Map(), invited: new Map(), answered: new Map(), fund: new Map(),
};
const add = (ch, name, detail) => {
  if (!name || String(name).trim().length < 4) return;
  const k = String(name).trim();
  if (!channels[ch].has(k)) channels[ch].set(k, { name: k, detail: [] });
  if (detail && channels[ch].get(k).detail.length < 6) channels[ch].get(k).detail.push(detail);
};

for (const r of interests) if (r.paid) add('pay', r.interest, r.name);
for (const m of badges?.members || []) {
  for (const b of m.badges || []) if (b.type === 'interest_representative' && b.employer) add('access', b.employer, m.member);
}
for (const g of (groups?.groups || []).filter((x) => x.kind === 'subject')) {
  add('convene', g.secretariat.host_organisation, g.name);
}
// Bodies invited to many consultations hold a standing place on the addressee
// lists, which is the entitlement; bodies invited once do not.
const inviteCount = new Map();
for (const c of invited?.per_consultation || []) {
  for (const o of c.names || []) {
    const k = String(o.name || '').trim();
    if (k.length < 4) continue;
    inviteCount.set(k, (inviteCount.get(k) || 0) + 1);
  }
}
const STANDING = 20;   // consultations; below this it is an ad-hoc invitation
for (const [k, n] of inviteCount) if (n >= STANDING) add('invited', k, `${n} consultations`);
for (const e of engagement?.findings?.most_frequently_discussed || []) {
  if (e.reports_in_top_eight >= 2) add('answered', e.organisation, `${e.reports_in_top_eight} reports`);
}
// Money. Legal persons only: a natural-person donor is a private individual and
// this map is about organisations. The statutory thresholds mean absence here
// says nothing — everything below CHF 15,000 is invisible by design.
const fundTotals = new Map();
for (const d of finance?.donations || []) {
  if (d.donor_type !== 'legal' || !d.donor) continue;
  fundTotals.set(d.donor.trim(), (fundTotals.get(d.donor.trim()) || 0) + (d.value_chf || 0));
}
for (const [org, chf] of fundTotals) add('fund', org, `CHF ${Math.round(chf).toLocaleString('de-CH')}`);

// --- join across channels ---------------------------------------------------
// Every organisation named in any register becomes a candidate; candidates are
// merged when the shared matcher says they are the same body. The matcher is
// deliberately conservative (see lib/orgmatch.mjs), so a body appearing under
// two very different names counts twice and the channel counts UNDER-state.
const CH = Object.keys(channels);
const nodes = [];
for (const ch of CH) {
  for (const o of channels[ch].values()) {
    const hit = nodes.find((n) => sameBody(n.name, o.name));
    const target = hit || (nodes.push({ name: o.name, aliases: new Set(), channels: {} }), nodes.at(-1));
    target.aliases.add(o.name);
    if (o.name.length < target.name.length) target.name = o.name;
    (target.channels[ch] ??= []).push(...o.detail);
  }
}

// Not every body holding several channels is an outside interest. A canton is
// invited to every consultation because the constitution says so, and a
// governing party is answered in result reports because it is a governing
// party. Both belong in the data — they are real participants — but counting
// them in a list about lobbying access would be a category error, so they are
// typed and separated rather than deleted.
const CANTON_NAMES = /^(aargau|appenzell.*|basel.*|bern|freiburg|fribourg|gen(è|e)ve|genf|glarus|graub(ü|u)nden|jura|luzern|neuenburg|neuch(â|a)tel|nidwalden|obwalden|schaffhausen|schwyz|solothurn|st\.? ?gallen|tessin|ticino|thurgau|uri|waadt|vaud|wallis|valais|zug|z(ü|u)rich)$/i;
const STATE = /(staatskanzlei|regierungsrat|kanton\b|canton\b|bundesamt|departement|d(é|e)partement|konferenz der kantonalen|conf(é|e)rence des|eidgen(ö|o)ssisch|bundesrat|bundesgericht|gemeinde\b|stadt\b|ville de)/i;
const PARTY = /(\bpartei\b|\bparti\b|\bpartito\b|^(die mitte|le centre|fdp|svp|sp\b|glp|evp|edu|gr(ü|u)ne|les vert)|\bdie liberalen\b)/i;
const typeOf = (name) => (CANTON_NAMES.test(String(name).trim()) || STATE.test(name)) ? 'canton or state body'
  : PARTY.test(name) ? 'political party' : 'interest body';

const scored = nodes.map((n) => ({
  type: typeOf(n.name),
  organisation: n.name,
  aliases: [...n.aliases].filter((a) => a !== n.name),
  channels: Object.keys(n.channels).sort(),
  channel_count: Object.keys(n.channels).length,
  paid_mandates_with: n.channels.pay ? [...new Set(n.channels.pay)] : [],
  pass_sponsored_by: n.channels.access ? [...new Set(n.channels.access)] : [],
  groups_convened: n.channels.convene ? [...new Set(n.channels.convene)] : [],
  consultation_standing: n.channels.invited?.[0] || null,
  disclosed_contributions: n.channels.fund ? [...new Set(n.channels.fund)] : [],
  argued_with_in: n.channels.answered?.[0] || null,
})).sort((a, b) => b.channel_count - a.channel_count || a.organisation.localeCompare(b.organisation));

const dist = {};
for (const s of scored) dist[s.channel_count] = (dist[s.channel_count] || 0) + 1;
const interestBodies = scored.filter((s) => s.type === 'interest body');
const multi = interestBodies.filter((s) => s.channel_count >= 3);
const multiOther = scored.filter((s) => s.type !== 'interest body' && s.channel_count >= 3);
const perChannel = Object.fromEntries(CH.map((c) => [c, channels[c].size]));

const doc = {
  schema: 'evidence-layer/access-map@1',
  generated_at: new Date().toISOString(),
  question: 'Switzerland has no lobbyist register. It has five separate entitlements in five separate registers. How many does one organisation hold at once?',
  channels: {
    pay: 'A paid mandate held by a sitting parliamentarian (official register of interests).',
    access: 'An Art. 69 ParlG pass to the non-public parts of the parliament building, sponsored by a member.',
    convene: 'The secretariat of an Art. 63 ParlG parliamentary group.',
    invited: `A place on consultation addressee lists in at least ${STANDING} consultations — a standing entitlement rather than an ad-hoc invitation.`,
    answered: 'A submission the administration argues with, in the body of at least two result reports.',
    fund: 'A disclosed contribution to a party or a campaign under Art. 76b ff. BPR — which begins at CHF 15,000, so everything smaller is invisible here by law.',
  },
  coverage: {
    organisations_per_channel: perChannel,
    distinct_organisations_after_matching: scored.length,
    channel_count_distribution: dist,
    interest_bodies_holding_three_or_more: multi.length,
    cantons_state_bodies_and_parties_holding_three_or_more: multiOther.length,
    typing: 'Cantons, state bodies and political parties are typed and reported separately. A canton is invited to every consultation because the constitution requires it, and a governing party is argued with in result reports because it is a governing party; counting either as lobbying access would be a category error.',
  },
  findings: {
    multi_channel_interest_bodies: multi,
    multi_channel_cantons_state_bodies_and_parties: multiOther,
    top_by_channel_count: scored.slice(0, 60),
  },
  caveats: [
    'This counts CHANNELS, not influence. Holding four lawful routes into the process is not evidence that any of them was used, or that using them changed anything. No register records outcomes.',
    'Every channel here is lawful, ordinary, and published by the state. The point of the count is that no register joins to any other, so the total is not visible anywhere — not that any individual entitlement is improper.',
    'Organisation names are matched with a deliberately conservative rule (scripts/lib/orgmatch.mjs). A body appearing under two sufficiently different names is counted as two bodies, so channel counts UNDER-state and never over-state.',
    `The "invited" channel uses a threshold of ${STANDING} consultations to separate a standing place on the addressee lists from a one-off invitation. The threshold is a judgement; the underlying counts are published in participation.json.`,
    'The "answered" channel rests on the engagement measure, which counts mentions and cannot distinguish agreement from rejection.',
    'The money channel only exists from 2023, when federal disclosure rules came into force, and only above the statutory thresholds. An organisation that funded politics before then, or funds it in amounts below CHF 15,000, holds this door without appearing to.',
    'Coverage differs sharply between channels: the pass and group registers are current snapshots, the consultation data spans thirty years. An organisation active in the 1990s and gone today can score on invitation without holding any current channel.',
    'Absence means nothing. A body with one channel may simply be matched under a name the other registers spell differently.',
  ],
  sources: {
    interests: 'https://ws.parlament.ch/odata.svc/PersonInterest',
    passes: badges?.source,
    groups: groups?.source,
    consultations: 'https://fedlex.data.admin.ch',
    finance: 'https://politikfinanzierung.efk.admin.ch',
  },
};
writeFileSync(`${OUT}/access_map.json`, JSON.stringify(doc, null, 1));
console.log(`channels: ${CH.map((c) => `${c}=${perChannel[c]}`).join(' · ')}`);
console.log(`${scored.length} distinct organisations after matching · ${multi.length} INTEREST BODIES hold three or more channels (${multiOther.length} cantons/state bodies/parties reported separately)`);
console.log('distribution:', JSON.stringify(dist));
for (const s of multi.slice(0, 20)) console.log(`  ${s.channel_count}  ${s.organisation.slice(0, 52).padEnd(52)} [${s.channels.join(',')}]`);
