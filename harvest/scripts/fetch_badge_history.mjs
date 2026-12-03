// Nine years of lobby building-access, reconstructed from the Internet Archive.
//
// Switzerland has no lobbyist register. What it has is Art. 69 ParlG: each
// member of the National Council may issue two passes to the non-public parts
// of the parliament building, and the holders must be publicly registered. The
// register is republished as a PDF that OVERWRITES the previous one — so the
// federal record shows only today.
//
// The Internet Archive kept 53 distinct versions back to February 2017. Parsing
// them with the same parser as the live file turns a snapshot into a time
// series: who has held access, sponsored by whom, and for how long. Nobody
// publishes this, because nobody has assembled it.
import { writeFileSync, mkdirSync, existsSync, readFileSync, readdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

// Node's fetch (undici) cannot complete a TLS handshake with web.archive.org in
// this environment — it throws "fetch failed" for every request, with or without
// custom headers, while curl to the identical URL succeeds. So Archive requests
// go through curl. Verified rather than assumed: the same URL returns a valid
// 15-page PDF via curl and throws via fetch.
function curlGet(url, out) {
  execFileSync('curl', ['-sSL', '--max-time', '120', '-A', UA, '-o', out, url], { stdio: ['ignore', 'pipe', 'pipe'] });
}
function curlJson(url) {
  return JSON.parse(execFileSync('curl', ['-sSL', '--max-time', '120', '-A', UA, url], { encoding: 'utf8', maxBuffer: 32e6 }));
}
import { parseBadgeText, redactPrivateHolders } from './lib/badge_parse.mjs';

const TARGET = 'parlament.ch/centers/documents/de/zutrittsberechtigte-nr.pdf';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
mkdirSync('db/badge-history', { recursive: true });

// The Archive's CDX endpoint answers with an HTML error page when it is busy,
// and JSON.parse on that killed the whole run. A watchdog that is meant to run
// unattended must not lose nine years of already-downloaded history because an
// index call was rate-limited, so a failed listing falls back to the captures
// already on disk and says so.
let stamps = [];
let listingSource = 'Internet Archive CDX index';
try {
  const raw = curlJson(`https://web.archive.org/cdx/search/cdx?url=${TARGET}&output=json&fl=timestamp,digest&collapse=digest&limit=300`);
  if (!Array.isArray(raw)) throw new Error('CDX did not return a list');
  stamps = (raw[0]?.[0] === 'timestamp' ? raw.slice(1) : raw).map((r) => r[0]);
} catch (e) {
  listingSource = `local cache (CDX unavailable: ${String(e.message).split('\n')[0].slice(0, 80)})`;
  stamps = readdirSync('db/badge-history').filter((f) => /^\d{14}\.pdf$/.test(f)).map((f) => f.slice(0, 14)).sort();
}
if (!stamps.length) throw new Error('no archived versions available, from the index or the cache');
console.log(`archived versions: ${stamps.length} (${stamps[0]?.slice(0, 8)} → ${stamps.at(-1)?.slice(0, 8)}) via ${listingSource}`);

const snapshots = [];
let ok = 0, bad = 0;
for (const ts of stamps) {
  const pdf = `db/badge-history/${ts}.pdf`;
  try {
    if (!existsSync(pdf)) {
      // the "id_" raw-content modifier is refused here; the plain replay URL
      // returns the original PDF unmodified for non-HTML assets
      curlGet(`https://web.archive.org/web/${ts}/https://www.${TARGET}`, pdf);
      if (!existsSync(pdf) || readFileSync(pdf).length < 20000) throw new Error('too small to be the register');
      await sleep(1200);                       // the Archive is a donated resource
    }
    const text = execFileSync('pdftotext', ['-layout', pdf, '-'], { encoding: 'utf8', maxBuffer: 64e6 });
    const parsed = parseBadgeText(text);
    if (!parsed || parsed.members.length < 50) throw new Error(`parsed only ${parsed?.members.length ?? 0} members`);
    const reps = parsed.members.flatMap((m) => m.badges
      .filter((b) => b.type === 'interest_representative')
      .map((b) => ({ member: m.member, faction: m.faction, canton: m.canton, holder: b.holder, employer: b.employer })));
    snapshots.push({ timestamp: ts, date: `${ts.slice(0, 4)}-${ts.slice(4, 6)}-${ts.slice(6, 8)}`,
      register_date: parsed.register_date, members: parsed.members.length, interest_representatives: reps.length, reps });
    ok++;
  } catch (e) {
    bad++;
  }
  process.stdout.write(`\r  snapshots parsed: ${ok} · unusable: ${bad}`);
}
console.log();
snapshots.sort((a, b) => a.timestamp.localeCompare(b.timestamp));

// --- continuity: how long has each (sponsor, employer) relationship persisted?
const spans = new Map();
for (const s of snapshots) {
  for (const r of s.reps) {
    if (!r.employer) continue;
    const key = `${r.member}||${r.employer}`;
    if (!spans.has(key)) spans.set(key, { member: r.member, faction: r.faction, employer: r.employer, first: s.date, last: s.date, snapshots: 0, holders: new Set() });
    const e = spans.get(key);
    e.last = s.date; e.snapshots++; e.holders.add(r.holder);
    if (s.date < e.first) e.first = s.date;
  }
}
const relationships = [...spans.values()]
  // Pass holders are counted, never named: even registered lobbyists are private
  // individuals for this derived series (ADR-0008 addendum); the sponsoring member and
  // the employer organisation carry the accountability.
  .map((e) => { const { holders, ...rest } = e; return { ...rest, holders_count: holders.size, years: +(((Date.parse(e.last) - Date.parse(e.first)) / 31557600000)).toFixed(1) }; })
  .filter((e) => e.snapshots >= 3)
  // alphabetical, not by duration: a list ordered by years of access would rank named members
  .sort((a, b) => String(a.employer).localeCompare(String(b.employer)) || String(a.member).localeCompare(String(b.member)));

const doc = {
  schema: 'evidence-layer/badge-history@1',
  generated_at: new Date().toISOString(),
  question: 'Who has held access to the non-public parts of the parliament building, sponsored by whom, and for how long?',
  legal_basis: 'Art. 69 Abs. 2 ParlG — two passes per member; holders and their functions must be entered in a publicly inspectable register.',
  why_this_is_not_otherwise_available: 'The federal register is republished as a PDF that overwrites its predecessor, so the official record shows only the current state. This series is reconstructed from Internet Archive captures.',
  source: { live: `https://www.${TARGET}`, archive: 'http://web.archive.org/cdx/search/cdx' },
  coverage: { archived_versions: stamps.length, parsed: ok, unusable: bad,
              span: snapshots.length ? [snapshots[0].date, snapshots.at(-1).date] : null,
              distinct_sponsor_employer_relationships: spans.size },
  ethics: {
    not_an_accusation: true,
    framing: 'Sponsoring a building pass is a lawful power every member holds, and long-standing access often reflects an ordinary working relationship. These rows record who granted access to whom and when — facts the register itself publishes, assembled over time.',
    right_of_reply: 'Any person named may request correction; corrections are published alongside the entry.',
  },
  caveats: [
    'Archive coverage is uneven: gaps of many months exist, so "continuous" means present in every captured version, not necessarily every day.',
    'Employer strings are free text in the register and vary in spelling and abbreviation between versions; the same body may appear under several forms and be counted separately.',
    'A relationship appearing in few snapshots may simply span a gap in the archive.',
  ],
  // full relationship list, not a top-N slice: downstream joins need all of it
  // (an earlier version published only the top 40 and every join silently
  // examined 40 relationships while appearing to examine the archive)
  relationships,
  snapshots: snapshots.map(({ reps, ...rest }) => rest),
};
writeFileSync('public/data/badge_history.json', JSON.stringify(doc, null, 1));
console.log(`parsed ${ok} snapshots spanning ${doc.coverage.span?.join(' → ')}`);
console.log(`distinct sponsor↔employer relationships: ${spans.size}`);
