// Alert events derived from key snapshots of the published data files (WP16, STRATEGY lever 4: events instead of archive).
//
// Rules honoured here:
//  1. No scoring/ranking; no "important/suspicious" labels. Titles are neutral.
//     No person is named: events live on the ORGANISATION side only. Register rows carry an MP's
//     name and building passes carry member/holder/staff; those fields are never read into an
//     event, and pass events are not produced at all (private-persons rule, ADR-0008).
//  2. Every number comes from a data file (the digest, procurement.json).
import { createHash } from 'node:crypto';

export const CAVEAT = 'Eine Änderung markiert, wann die Quelle aktualisiert wurde, nicht wann sich die Tatsache geändert hat. Register werden korrigiert und rückwirkend ergänzt.';
export const TOPICS = ['interests', 'groups', 'consultations', 'procurement'];
export const TOPIC_TITLES = {
  all: 'Alle Ereignisse', interests: 'Interessenbindungen', groups: 'Parlamentarische Gruppen',
  consultations: 'Vernehmlassungen', procurement: 'Beschaffungen',
};
export const PROCUREMENT_THRESHOLD_CHF = 1_000_000;

const SRC = {
  interests: { id: 'ws.parlament.ch/PersonInterest', url: 'https://ws.parlament.ch/odata.svc/PersonInterest' },
  groups: { id: 'parlament.ch/gruppen-der-bundesversammlung', url: 'https://www.parlament.ch/centers/documents/de/gruppen-der-bundesversammlung.pdf' },
  consultations: { id: 'fedlex/consultations', url: 'https://fedlex.data.admin.ch/sparqlendpoint' },
  procurement: { id: 'bkb.admin.ch/procurement', url: 'https://www.bkb.admin.ch' },
  mandates: { id: 'lobbywatch/mandates', url: 'https://lobbywatch.ch' },
};

export const hash = (...parts) => createHash('sha256').update(parts.join('\u0001')).digest('hex').slice(0, 16);
const clean = (s) => (s == null ? null : String(s).replace(/\s+/g, ' ').trim() || null);

function mk({ type, topic, date, orgs, src, field, from, to, title, summary, key, extra }) {
  const organisations = [...new Set(orgs.map(clean).filter(Boolean))].sort();
  return {
    id: 'ev-' + hash(type, key, field, String(from), String(to)),
    type, topic, date,
    organisations,
    source: { ...SRC[src], ...(extra || {}) },
    changed_field: { field, from: from ?? null, to: to ?? null },
    title, summary: summary || null,
    caveat: CAVEAT,
  };
}

export const procurementKey = (c) => [c.year, c.department, c.unit, c.supplier, c.object, c.from, c.value_chf].join('|');


// ---- snapshots of the published data files --------------------------------
// State holds keys only, never persons: organisation names from the mandates and the
// interest register (the MP/person field is not read), group name -> hosting organisation
// (chairs and secretariat contact are not read), consultation uri -> dates/status, and
// hashed procurement contract keys.
// Older register versions put a person or a personal e-mail in the host field (removed upstream,
// b4e1a33). Such values are treated as "withheld" (null) so a baseline never leaks them.
// A secretariat entry that is contact data (an e-mail, a phone number, a salutation) is not an organisation:
// older parses of the groups register stored "Puidoux, +41 21 …" as the host. Such values are dropped whole,
// so neither the contact nor the place left over from it becomes an organisation or a feed.
// Official consultation titles sometimes name the member whose motion is being implemented
// ("Umsetzung Motion 24.3202 Candinas Martin", "Motionen Ettlin Erich 24.3372"). Events name no person, so a
// name right after or right before a business number is cut; the number still identifies the motion.
const NOT_A_NAME = new Set(['Motion', 'Motionen', 'Postulat', 'Postulate', 'Initiative', 'Initiativen', 'Standesinitiative',
  'Parlamentarische', 'Kommission', 'Umsetzung', 'Pa', 'Iv', 'Der', 'Die', 'Das', 'Und']);
const W = "[A-ZÄÖÜÉÈ][a-zäöüéèàâêîôûçë'’]+(?:-[A-ZÄÖÜÉÈ][a-zäöüéèàâêîôûçë'’]+)?";
const AFTER = new RegExp(`(\\b\\d{2}\\.\\d{3,4})\\s+(${W}(?:\\s+${W}){0,2})(?=\\s*(?:[),;]|\\bund\\b|$))`, 'gu');
const INITIATIVE = new RegExp(`(\\b\\d{2}\\.\\d{3,4}\\s+[nsNS]\\s+[Pp]a\\.\\s*Iv\\.)\\s+(${W}(?:\\s+${W}){0,2})\\.`, 'gu');
const BEFORE = new RegExp(`(${W})\\s+(${W})\\s+(?=\\d{2}\\.\\d{3,4}\\b)`, 'gu');
export const noPersons = (t) => (t == null ? t : String(t)
  .replace(AFTER, (m, num, name) => (name.split(/\s+/).some((w) => NOT_A_NAME.has(w)) ? m : num))
  .replace(INITIATIVE, (m, head, name) => (name.split(/\s+/).some((w) => NOT_A_NAME.has(w)) ? m : head))
  .replace(BEFORE, (m, a, b) => (NOT_A_NAME.has(a) || NOT_A_NAME.has(b) ? m : '')));

export const CONTACT = /@|\+?\d[\d\s/().-]{7,}\d|^(frau|herr|madame|monsieur|mme|mr|mrs|ms)\b/i;
export const orgOnly = (h) => { const v = clean(h); return !v || CONTACT.test(v) ? null : v; };
const uniq = (a) => [...new Set(a.map(clean).filter(Boolean))].sort();

/** files: { mandates, person_interest, parl_groups, consultations, procurement } (parsed JSON, any may be null) */
export function snapshot(files) {
  const g = {};
  for (const x of files.parl_groups?.groups || []) g[x.name] = orgOnly(x.secretariat?.host_organisation);
  const c = {};
  for (const x of files.consultations || []) c[x.uri] = { title: noPersons(clean(x.title_de)), start: x.start ?? null, end: x.end ?? null, status: x.status ?? null, institutions: x.institutions || [] };
  return {
    mandate_orgs: uniq((files.mandates || []).map((m) => m.organization_name)),
    register_orgs: uniq((files.person_interest || []).map((r) => r.interest)),
    groups: g,
    consultations: c,
    procurement: (files.procurement?.contracts || []).map((x) => hash(procurementKey(x))).sort(),
  };
}

/** prev, now: snapshots. files: the current parsed files (for procurement detail). ctx: { date } */
export function eventsFromStates(prev, now, files = {}, ctx = {}) {
  const date = ctx.date;
  const out = [];
  if (!prev) return out;

  for (const [k, srcKey] of [['mandate_orgs', 'mandates'], ['register_orgs', 'interests']]) {
    const before = new Set(prev[k] || []), after = new Set(now[k] || []);
    const field = srcKey === 'mandates' ? 'mandates.organization_name' : 'PersonInterest.interest';
    for (const o of after) if (!before.has(o)) out.push(mk({ type: 'interest_declared', topic: 'interests', date, orgs: [o], src: srcKey,
      field, from: null, to: o, title: `Neue Interessenbindung deklariert: ${o}`, key: `add|${srcKey}|${o}` }));
    for (const o of before) if (!after.has(o)) out.push(mk({ type: 'interest_ended', topic: 'interests', date, orgs: [o], src: srcKey,
      field, from: o, to: null, title: `Interessenbindung nicht mehr deklariert: ${o}`, key: `rm|${srcKey}|${o}` }));
  }

  // Parliamentary groups
  for (const [n, host] of Object.entries(now.groups || {})) {
    const before = orgOnly(prev.groups?.[n]); // the stored state may predate the contact filter
    if (!(n in prev.groups)) out.push(mk({ type: 'group_new', topic: 'groups', date, orgs: [n, host], src: 'groups',
      field: 'groups.name', from: null, to: n, title: `Neue parlamentarische Gruppe im Register: ${n}`, key: `new|${n}` }));
    else if (before && host && before !== host) out.push(mk({ type: 'group_secretariat_changed', topic: 'groups', date, orgs: [n, before, host], src: 'groups',
      field: 'secretariat.host_organisation', from: before, to: host,
      title: `Sekretariat einer parlamentarischen Gruppe gewechselt: ${n}`, key: `sec|${n}|${before}|${host}` }));
  }
  for (const [n, host] of Object.entries(prev.groups || {})) {
    if (!(n in now.groups)) out.push(mk({ type: 'group_gone', topic: 'groups', date, orgs: [n, orgOnly(host)], src: 'groups',
      field: 'groups.name', from: n, to: null, title: `Parlamentarische Gruppe nicht mehr im Register: ${n}`,
      summary: 'Auflösung oder Umbenennung sind in der Quelle nicht unterscheidbar.', key: `gone|${n}` }));
  }

  // Consultations
  for (const [uri, c] of Object.entries(now.consultations || {})) {
    const p = prev.consultations?.[uri];
    const extra = { url: uri };
    if (!p) { out.push(mk({ type: 'consultation_opened', topic: 'consultations', date, orgs: c.institutions, src: 'consultations',
      field: 'consultation.uri', from: null, to: uri, extra, title: `Neue Vernehmlassung eröffnet: ${c.title}`, key: `open|${uri}` })); continue; }
    for (const f of ['status', 'start', 'end']) {
      if (p[f] === c[f]) continue;
      const closed = f === 'end' && c.end && c.end <= date;
      out.push(mk({ type: closed ? 'consultation_closed' : 'consultation_changed', topic: 'consultations', date, orgs: c.institutions, src: 'consultations',
        field: `consultation.${f}`, from: p[f], to: c[f], extra,
        title: closed ? `Vernehmlassung abgeschlossen: ${c.title}` : `Vernehmlassung geändert (${f}): ${c.title}`, key: `chg|${uri}|${f}` }));
    }
  }

  // Procurement: contracts not in the previous snapshot, at or above the threshold.
  const had = new Set(prev.procurement || []);
  for (const c of files.procurement?.contracts || []) {
    if ((c.value_chf || 0) < PROCUREMENT_THRESHOLD_CHF) continue;
    const k = hash(procurementKey(c));
    if (had.has(k)) continue;
    out.push(mk({ type: 'procurement_award', topic: 'procurement', date: c.from || date, orgs: [c.supplier, c.department].filter(Boolean), src: 'procurement',
      field: 'contract.value_chf', from: null, to: c.value_chf,
      title: `Neuer Beschaffungszuschlag ab CHF ${PROCUREMENT_THRESHOLD_CHF.toLocaleString('de-CH')}: ${c.supplier ? clean(c.supplier) : 'Lieferant nicht als juristische Person erkennbar'}`,
      summary: clean(c.object), key: `proc|${k}` }));
  }
  return out;
}

/** Merge into a persistent log, keyed by stable id (history survives later runs). */
export function mergeEvents(prevEvents, fresh) {
  const m = new Map((prevEvents || []).map((e) => [e.id, e]));
  for (const e of fresh) if (!m.has(e.id)) m.set(e.id, e);
  return [...m.values()].sort((a, b) => (b.date || '').localeCompare(a.date || '') || a.id.localeCompare(b.id));
}

// ---- Atom 1.0 ------------------------------------------------------------
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[c]));
const xmlSafe = (s) => String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g, '');

export const orgSlug = (o) => {
  const base = o.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 48);
  return `${base || 'org'}-${hash(o).slice(0, 6)}`;
};

const entry = (e) => `  <entry>
    <id>tag:swiss-transparency,2026:alert:${esc(e.id)}</id>
    <title>${esc(xmlSafe(e.title))}</title>
    <updated>${esc(e.date)}T00:00:00Z</updated>
    <category term="${esc(e.type)}"/>
${e.source.url ? `    <link rel="related" href="${esc(e.source.url)}"/>\n` : ''}    <summary type="text">${esc(xmlSafe([
    `Feld: ${e.changed_field.field} (${e.changed_field.from ?? '–'} → ${e.changed_field.to ?? '–'}).`,
    e.summary, `Quelle: ${e.source.id}.`, e.caveat].filter(Boolean).join(' ')))}</summary>
  </entry>`;

export function atomFeed({ slug, title, events, base = 'tag:swiss-transparency,2026:feed:' }) {
  const updated = events.reduce((m, e) => (e.date > m ? e.date : m), '1970-01-01');
  return `<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="de">
  <id>${esc(base + slug)}</id>
  <title>${esc(xmlSafe(title))}</title>
  <subtitle>Änderungen in öffentlichen Registern. Keine Bewertung; eine Änderung ist kein Befund.</subtitle>
  <updated>${updated}T00:00:00Z</updated>
  <link rel="self" href="${esc(slug)}.xml"/>
${events.map(entry).join('\n')}
</feed>
`;
}

export function buildFeeds(events) {
  const feeds = { all: { title: `Swiss Transparency: ${TOPIC_TITLES.all}`, events } };
  for (const t of TOPICS) feeds[t] = { title: `Swiss Transparency: ${TOPIC_TITLES[t]}`, events: events.filter((e) => e.topic === t) };
  const orgs = new Map();
  for (const e of events) for (const o of e.organisations) { if (!orgs.has(o)) orgs.set(o, []); orgs.get(o).push(e); }
  for (const [o, evs] of orgs) feeds[`org-${orgSlug(o)}`] = { title: `Swiss Transparency: ${o}`, events: evs };
  return Object.fromEntries(Object.entries(feeds).map(([slug, f]) => [slug, atomFeed({ slug, ...f })]));
}
