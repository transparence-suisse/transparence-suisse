import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { snapshot, eventsFromStates, buildFeeds, mergeEvents } from './lib/alerts.mjs';

const ORG = `Müller & Söhne <AG> "Q" 'x'`;
const before = {
  mandates: [{ organization_name: 'Alt AG', politician_id: 'p1' }, { organization_name: 'Bleibt AG', politician_id: 'p2' }],
  person_interest: [{ name: 'Hans Muster', interest: 'Alt Verein' }],
  parl_groups: { groups: [
    { name: 'G1', secretariat: { host_organisation: 'A' }, presidents: [{ name: 'Chair Person' }] },
    { name: 'G2', secretariat: { host_organisation: 'Frau Erika Beispiel' } },
    { name: 'GoneGroup', secretariat: { host_organisation: 'H' } }] },
  consultations: [{ uri: 'u1', title_de: 'T1', start: '2026-01-01', end: null, status: 's', institutions: ['Bundesrat'] }],
  procurement: { contracts: [{ year: 2023, supplier: 'S0', value_chf: 2e6, from: '2023-01-01' }] },
};
const after = {
  mandates: [{ organization_name: 'Bleibt AG' }, { organization_name: ORG, politician_id: 'p3' }],
  person_interest: [{ name: 'Erika Musterfrau', interest: 'Neuer Verein' }],
  parl_groups: { groups: [
    { name: 'G1', secretariat: { host_organisation: 'B' }, presidents: [{ name: 'Chair Person' }] },
    { name: 'G2', secretariat: { host_organisation: 'C' } },
    { name: 'NewGroup', secretariat: { host_organisation: 'H' } }] },
  consultations: [
    { uri: 'u1', title_de: 'T1', start: '2026-01-01', end: '2026-12-01', status: 's', institutions: ['Bundesrat'] },
    { uri: 'u2', title_de: 'Gesetz X & Y', start: '2026-12-01', end: '2027-03-01', status: 's', institutions: ['EDI'] }],
  procurement: { contracts: [
    { year: 2023, supplier: 'S0', value_chf: 2e6, from: '2023-01-01' },
    { year: 2026, supplier: 'S1 & Co', value_chf: 3e6, from: '2026-11-30', department: 'VBS', object: 'Obj' },
    { year: 2026, supplier: 'Klein', value_chf: 5e4, from: '2026-11-30' }] },
};
const run = () => eventsFromStates(snapshot(before), snapshot(after), after, { date: '2026-12-02' });

describe('alert events from snapshot diffs', () => {
  it('builds typed events with stable ids, source, field and caveat', () => {
    const ev = run();
    const types = ev.reduce((m, e) => ({ ...m, [e.type]: (m[e.type] || 0) + 1 }), {});
    expect(types).toEqual({ interest_declared: 2, interest_ended: 2, group_new: 1, group_gone: 1, group_secretariat_changed: 1,
      consultation_opened: 1, consultation_closed: 1, procurement_award: 1 });
    expect(run().map((e) => e.id)).toEqual(ev.map((e) => e.id));
    for (const e of ev) {
      expect(e.id).toMatch(/^ev-[0-9a-f]{16}$/);
      expect(e.source.id).toBeTruthy();
      expect(e.changed_field.field).toBeTruthy();
      expect(e.caveat).toMatch(/Quelle aktualisiert/);
      expect(e.organisations.length).toBeGreaterThan(0);
    }
    expect(ev.find((e) => e.title === 'Neue Interessenbindung deklariert: Neuer Verein')).toBeTruthy();
  });
  it('no baseline means no events', () => {
    expect(eventsFromStates(null, snapshot(after), after, { date: '2026-12-02' })).toEqual([]);
  });
  it('a withheld or personal host in an older baseline is not an event', () => {
    // G2: baseline host was a person ("Frau ..."); treated as withheld, so no change event
    expect(run().filter((e) => e.type === 'group_secretariat_changed').map((e) => e.title)).toEqual([expect.stringContaining('G1')]);
    expect(JSON.stringify(snapshot(before))).not.toContain('Rohner');
  });
  it('names no person', () => {
    const s = JSON.stringify(run()) + JSON.stringify(snapshot(after)) + Object.values(buildFeeds(run())).join('');
    for (const n of ['Musterfrau', 'Hans Muster', 'Chair Person', 'Rohner', 'p1', '"p3"']) expect(s).not.toContain(n);
  });
  it('merging keeps history and does not duplicate', () => {
    const a = run();
    expect(mergeEvents(a, run()).length).toBe(a.length);
  });
});

describe('Atom feeds', () => {
  const feeds = buildFeeds(run());
  it('has topic feeds and per-organisation feeds only for organisations with events', () => {
    for (const t of ['all', 'interests', 'groups', 'consultations', 'procurement']) expect(feeds).toHaveProperty(t);
    const orgFeeds = Object.keys(feeds).filter((k) => k.startsWith('org-'));
    expect(orgFeeds.length).toBeGreaterThan(0);
    for (const k of orgFeeds) expect(feeds[k]).toContain('<entry>');
  });
  it('is well-formed and deterministic', () => {
    for (const xml of Object.values(feeds)) checkXml(xml);
    expect(buildFeeds(run())).toEqual(feeds);
  });
  it('escapes &, <, > and quotes in organisation names, and strips illegal control chars', () => {
    expect(feeds.all).toContain('Müller &amp; Söhne &lt;AG&gt; &quot;Q&quot; &apos;x&apos;');
    expect(feeds.all).toContain('Gesetz X &amp; Y');
    expect(feeds.all).not.toContain('<AG>');
    const ev = run().slice(0, 1).map((e) => ({ ...e, title: `a\u0001b & c` }));
    const xml = buildFeeds(ev).all;
    expect(xml).toContain('ab &amp; c');
    checkXml(xml);
  });
  it('entry ids are unique within a feed and stable across runs', () => {
    const ids = [...feeds.all.matchAll(/<entry>\s*<id>([^<]+)<\/id>/g)].map((m) => m[1]);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids.length).toBe(run().length);
  });
});

// Minimal well-formedness check (no XML parser is in package-lock): XML declaration, balanced
// tags, only the five predefined entities, no raw '<' in text or attribute values.
function checkXml(xml) {
  expect(xml.startsWith('<?xml')).toBe(true);
  const body = xml.replace(/<\?xml[^>]*\?>/, '');
  expect(/&(?!(amp|lt|gt|quot|apos);)/.test(body)).toBe(false);
  expect(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/.test(body)).toBe(false);
  const stack = [];
  const tag = /<(\/?)([A-Za-z][\w:-]*)((?:\s+[\w:-]+="[^"<]*")*)\s*(\/?)>/g;
  const stripped = body.replace(tag, (m, close, name, _a, self) => {
    if (!self) { if (close) expect(stack.pop()).toBe(name); else stack.push(name); }
    return '';
  });
  expect(stack).toEqual([]);
  expect(stripped.includes('<') || stripped.includes('>')).toBe(false);
}

describe('published alert outputs (if built)', () => {
  const names = new Set();
  const addName = (n) => { if (typeof n === 'string' && n.trim().length > 4) names.add(n.trim()); };
  const rd = (f) => (existsSync(f) ? JSON.parse(readFileSync(f, 'utf8')) : null);
  const badges = rd('public/data/badges.json');
  for (const m of badges?.members || []) { addName(m.member); for (const b of m.badges) addName(b.holder); }
  const walk = (o, inStaff) => {
    if (Array.isArray(o)) o.forEach((x) => walk(x, inStaff));
    else if (o && typeof o === 'object') for (const [k, v] of Object.entries(o)) {
      if (k === 'name' && inStaff) addName(v); else walk(v, inStaff || ['secretariat', 'staff', 'contact', 'presidents'].includes(k));
    }
  };
  walk(rd('public/data/parl_groups.json'), false);

  it('events.json and feeds contain no badge/secretariat/chair names', () => {
    if (!existsSync('public/feeds/events.json')) return;
    const text = [readFileSync('public/feeds/events.json', 'utf8'), ...readdirSync('public/feeds').map((f) => readFileSync(`public/feeds/${f}`, 'utf8'))].join('\n');
    for (const n of names) expect(text.includes(n), `leaks ${n}`).toBe(false);
  });
  it('events.json carries no scoring fields', () => {
    if (!existsSync('public/feeds/events.json')) return;
    expect(readFileSync('public/feeds/events.json', 'utf8')).not.toMatch(/"(score|rank|severity|importance|suspicious)"/i);
  });
});
