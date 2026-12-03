// Builds feeds/events.json (alerts.json is a retracted v1 name, banned in findings.test) + Atom feeds
// by diffing key snapshots of the published data files. Local only.
//
//   node scripts/build_alert_feed.mjs [--data=public/data] [--out=public/feeds]
//        [--state=db/alert-state.json] [--baseline=<dir with older data files>] [--date=YYYY-MM-DD]
//
// First run without --baseline records the state and emits no events. With --baseline the
// previous snapshot is computed from that directory instead of the state file.
import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync, rmSync } from 'node:fs';
import { dirname } from 'node:path';
import { snapshot, eventsFromStates, mergeEvents, buildFeeds, CAVEAT } from './lib/alerts.mjs';

const arg = (k, d) => (process.argv.find((a) => a.startsWith(`--${k}=`)) || '').slice(k.length + 3) || d;
const DATA = arg('data', 'public/data'), OUT = arg('out', 'public/feeds'), STATE = arg('state', 'db/alert-state.json');
const BASE = arg('baseline', null), date = arg('date', new Date().toISOString().slice(0, 10));

const read = (f) => (existsSync(f) ? JSON.parse(readFileSync(f, 'utf8')) : null);
const load = (dir) => Object.fromEntries(['mandates', 'person_interest', 'parl_groups', 'consultations', 'procurement'].map((n) => [n, read(`${dir}/${n}.json`)]));

const files = load(DATA);
const now = snapshot(files);
const prev = BASE ? snapshot(load(BASE)) : read(STATE);

const fresh = eventsFromStates(prev, now, files, { date });
mkdirSync(OUT, { recursive: true });
const old = BASE ? null : read(`${OUT}/events.json`);
const events = mergeEvents(old?.events, fresh);

writeFileSync(`${OUT}/events.json`, JSON.stringify({
  schema: 'evidence-layer/alerts@1',
  generated_at: `${date}T00:00:00Z`,
  derived_from: 'key snapshots of mandates, person_interest, parl_groups, consultations, procurement',
  what_this_is: 'Typed change events from the public registers, organisation side only. Not a finding, score or ranking.',
  caveat: CAVEAT,
  privacy: 'No MPs, pass holders, secretariat staff or interest representatives are named; building-pass changes are not emitted.',
  counts: Object.fromEntries([...events.reduce((m, e) => m.set(e.type, (m.get(e.type) || 0) + 1), new Map())].sort()),
  count: events.length,
  events,
}, null, 1) + '\n');

for (const f of readdirSync(OUT)) if (f.endsWith('.xml')) rmSync(`${OUT}/${f}`);
const feeds = buildFeeds(events);
for (const [slug, xml] of Object.entries(feeds)) writeFileSync(`${OUT}/${slug}.xml`, xml);
if (!BASE) { mkdirSync(dirname(STATE), { recursive: true }); writeFileSync(STATE, JSON.stringify(now)); }
console.log(`alerts: ${prev ? '' : 'baseline recorded; '}${events.length} events (${fresh.length} new), ${Object.keys(feeds).length} feeds`);
console.log(JSON.stringify(Object.fromEntries(events.reduce((m, e) => m.set(e.type, (m.get(e.type) || 0) + 1), new Map()))));
