// Parse the register of building-access badges (Zutrittsberechtigte).
//
// Under Art. 69 ParlG every member of parliament may issue TWO passes to the
// non-public parts of the parliament building, and the holders and their
// functions must be entered in a publicly inspectable register. That register
// is a PDF. It is the only formal lobby-access instrument Switzerland has —
// there is no lobbyist register — and the access is personally granted by a
// named member, which makes each row a factual, checkable relationship:
// this member let this person, working for this organisation, inside.
//
// Snapshots accumulate in db/badge-snapshots so the time series (who has held
// access, continuously, since when) can be built — nobody publishes that.
import { writeFileSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { parseBadgeText, redactPrivateHolders } from './lib/badge_parse.mjs';

const URL = 'https://www.parlament.ch/centers/documents/de/zutrittsberechtigte-nr.pdf';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';

const res = await fetch(URL, { headers: { 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(90000) });
if (!res.ok) throw new Error(`badge PDF HTTP ${res.status}`);
mkdirSync('db/badge-snapshots', { recursive: true });
const pdfPath = 'db/badge-snapshots/latest.pdf';
writeFileSync(pdfPath, Buffer.from(await res.arrayBuffer()));

const text = execFileSync('pdftotext', ['-layout', pdfPath, '-'], { encoding: 'utf8', maxBuffer: 32e6 });

// Parsing lives in scripts/lib/badge_parse.mjs so the live register and the
// nine-year Wayback series are read by exactly the same code. Two nearly-equal
// parsers over a time series would manufacture "changes" at every layout tweak.
const parsed = parseBadgeText(text);
if (parsed?.members) redactPrivateHolders(parsed.members);
if (!parsed) throw new Error('badge table header not found — layout changed');
const confirmed = parsed.members;
let nBadges = 0, nInterest = 0;
for (const m of confirmed) {
  for (const b of m.badges) {
    nBadges++;
    if (b.type === 'interest_representative') nInterest++;
  }
}

const stand = parsed.register_date;
const doc = {
  schema: 'evidence-layer/badges@1',
  chamber: 'National Council',
  register_date: stand,
  fetched_at: new Date().toISOString(),
  legal_basis: 'Art. 69 Abs. 2 ParlG — each member may have passes issued for two people; holders and their functions must be entered in a publicly inspectable register.',
  source: URL,
  counts: { members_listed: confirmed.length, badges: nBadges, interest_representatives: nInterest },
  members: confirmed,
};
const day = new Date().toISOString().slice(0, 10);
writeFileSync(`db/badge-snapshots/badges_${day}.json`, JSON.stringify(doc, null, 1));
writeFileSync('public/data/badges.json', JSON.stringify(doc, null, 1));
console.log(`badge register (Stand ${stand}): ${confirmed.length} members · ${nBadges} passes · ${nInterest} interest representatives`);
const top = confirmed.filter((m) => m.badges.some((b) => b.type === 'interest_representative')).length;
console.log(`members who granted access to at least one interest representative: ${top}`);
