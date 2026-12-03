// Cantonal and municipal award notices BEFORE the simap.ch relaunch (2024-07-01),
// read from archive.simap.ch, the public archive of the old platform.
//
// ACCESS ROUTE (checked 2026-12-02, documented in docs/measures/simap.md):
//   - the archive is a single-page app; its own front end calls a small JSON API on the
//     same host: POST /api/search (filters as JSON body, paged) and GET /api/detail?meldungsnummer=ID
//     (notice as JSON). No login, no cookie, no key.
//   - archive.simap.ch/robots.txt does not exist (the host answers the app shell, no Disallow rules).
//   - the archive publishes no terms of its own. The operator's general terms (AGB, same association
//     as www.simap.ch) forbid nothing here; the paid items are subscriptions and the www.simap.ch API.
//     The data are public notices. They carry the same notice as simap_awards.
//   - polite: sequential, at most 1 request per second, identifying User-Agent, every raw response
//     cached in db/simap_archive_cache/ (gitignored, never committed) so a rerun asks nothing twice.
//
// WHAT IS READ. The listing (search) gives for every award notice (type OB02 "Zuschlag") the procedure,
// authority name, CPV, date, order type, level and canton (through the filters). The detail (value,
// supplier, award date, justification) is read for a fixed 1-in-10 sample of ALL notices (id % 10 === 0),
// direct or not. Reading every detail page would take about seven hours at one request per second.
// Count shares use the full listing; value and justification figures come from the sample and are
// marked as estimates.
//
// PRIVACY: identical to fetch_simap.mjs: supplierIdentity() is imported, not copied. Contact persons,
// e-mail, phone and addresses are never read. The authority name is cut at the first line break and
// any segment that carries a postcode or street number is dropped.
//
//   node scripts/fetch_simap_archive.mjs [--from=2021-01-01] [--until=2024-06-30] [--cantons=ZH,VS] [--max-details=N] [--no-details]
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { gzipSync } from 'node:zlib';
import { scrubAuthority } from './lib/scrub.mjs';
import { supplierIdentityStrict, legalGround, NOTICE, NATURAL, CANTON_CODES } from './fetch_simap.mjs';

const BASE = 'https://archive.simap.ch/api';
const UA = 'swiss-transparency-research/0.1 (open research, polite sequential client)';
const DELAY_MS = 1100;
export const SAMPLE_MOD = 10;
const AUTH_LEVEL = { CANTON: 'cantonal', CANTON_OTHER: 'other_cantonal', MUNICIPALITY: 'communal', MUNICIPALITY_OTHER: 'other_communal' };
const PROC = { OPEN: 'open', RESTRICTED: 'selective', INVITATION: 'invitation', OTHER: 'direct' };
const ORDER = { SUPPLIES: 'supply', SERVICES: 'service', ARCHITECT: 'service', ENGINEER: 'service', WORKS: 'construction' };

// ---------------------------------------------------------------- pure helpers

export const procedureFromArchive = (p) => PROC[p] || 'other';
export const orderTypeFromArchive = (t) => ORDER[t] || null;
// ids are not uniformly distributed modulo 10 (none is divisible by 10), so the fixed sample is taken on a hash
export const inSample = (id) => createHash('sha1').update(String(id)).digest().readUInt32BE(0) % SAMPLE_MOD === 0;

// "Kanton Zürich, Baudirektion\nTiefbauamt" -> first line; drop segments carrying a postcode or house number.
export function authorityName(raw) {
  const first = String(raw || '').split(/\r?\n/)[0].trim();
  // contact data sometimes sits in the name field: e-mail addresses, phone numbers, web addresses
  const contact = /@|https?:|www\.|\.(?:ch|com|org|net)\b|(?:\+|0)\d[\d\s/.()-]{6,}|\b(?:Tel|Fax|Mobile|Natel)\b/i;
  const segs = first.split(/\s*,\s*/).filter((s) => s && !contact.test(s) && !/\b\d{4}\b|\s\d+[a-z]?$|^\d/.test(s));
  return scrubAuthority(segs.join(', ') || null);
}

export function isoDate(s) {
  const m = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(String(s || '').trim());
  return m ? `${m[3]}-${m[2]}-${m[1]}` : null;
}

// "140'412.65" -> 140412.65
export function swissNumber(s) {
  const n = Number(String(s ?? '').replace(/['’\s]/g, '').replace(',', '.'));
  return Number.isFinite(n) && String(s ?? '').trim() !== '' ? n : null;
}

const arr = (v) => (v === undefined || v === null || v === '' ? [] : Array.isArray(v) ? v : [v]);

function collect(o, key, out = []) {
  if (Array.isArray(o)) o.forEach((x) => collect(x, key, out));
  else if (o && typeof o === 'object') for (const [k, v] of Object.entries(o)) { if (k === key) out.push(...arr(v)); else collect(v, key, out); }
  return out;
}

const text = (v) => (typeof v === 'string' ? v : v && typeof v === 'object' ? Object.values(v).filter((x) => typeof x === 'string').join(' ') : '');

// One search row (+ optional detail JSON) -> the stored record. Same fields as simap_awards.
export function normalizeArchive(row, ctx, detail = null) {
  const procedure = procedureFromArchive(row.proc);
  let suppliers = [];
  let value = null;
  let awardDate = null;
  let justification = '';
  if (detail) {
    const ob = detail.OB02 || {};
    suppliers = collect(ob, 'PRIM.CONTRACTOR').map((c) => {
      const id = supplierIdentityStrict(c?.['CONTRACTOR.NAME']);
      const pr = c?.['CONTRACTOR.PRICE'] || {};
      const chf = String(pr.CURRENCY || '').toUpperCase() === 'CHF' ? swissNumber(pr['CONTRACTOR.PRICE.FROM']) : null;
      return { name: id.name, kind: id.kind, canton: null, value_chf: chf };
    });
    const priced = suppliers.filter((s) => s.value_chf !== null);
    value = priced.length ? Math.round(priced.reduce((s, x) => s + x.value_chf, 0)) : null;
    awardDate = isoDate(collect(ob, 'OB02.INFO.AWARD.DATE')[0]);
    justification = collect(ob, 'OB02.AWARD.REASON').map(text).join(' ').trim();
  }
  const ground = procedure === 'direct' && detail ? legalGround(justification) : null;
  return {
    id: String(row.id),
    project_id: row.projectid ?? null,
    notice_number: String(row.id),
    procedure,
    order_type: orderTypeFromArchive(row.contType),
    cpv: String(row.cpv || '').split(/\s*,\s*/)[0] || null,
    published: row.publicationDate || null,
    award_date: awardDate,
    authority: authorityName(row.authName),
    ...(row.authName && authorityName(row.authName) === null ? { authority_withheld: true } : {}),
    canton: ctx.canton,
    level: ctx.level,
    value_chf: value,
    justification_stated: procedure === 'direct' && detail ? justification.length > 0 : null,
    legal_ground: ground,
    ground_stated: procedure === 'direct' && detail ? ground !== null : null,
    detail: Boolean(detail),
    suppliers,
  };
}

// ---------------------------------------------------------------- network

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const arg = (n, d) => (process.argv.find((a) => a.startsWith(`--${n}=`)) || '').slice(n.length + 3) || d;
const flag = (n) => process.argv.includes(`--${n}`);
const CACHE = 'db/simap_archive_cache';

async function cached(dir, key, req) {
  const file = `${CACHE}/${dir}/${createHash('sha1').update(key).digest('hex')}.json`;
  if (existsSync(file)) return JSON.parse(readFileSync(file, 'utf8'));
  for (let attempt = 0; attempt < 3; attempt++) {
    await sleep(DELAY_MS * (attempt + 1));
    let r;
    try { r = await fetch(req.url, { method: req.method || 'GET', headers: { 'User-Agent': UA, Accept: 'application/json', ...(req.body ? { 'Content-Type': 'application/json' } : {}) }, body: req.body, signal: AbortSignal.timeout(30000) }); }
    catch { await sleep(3000); continue; }
    // a 500 on one notice is permanent (the archive has no such detail); only 429 is waited out
    if (r.status === 429) { await sleep(8000 * (attempt + 1)); continue; }
    if (r.status >= 500 && attempt === 0) { await sleep(2000); continue; }
    if (!r.ok) throw new Error(`${r.status} ${req.url}`);
    const j = await r.json();
    writeFileSync(file, JSON.stringify(j));
    return j;
  }
  throw new Error(`gave up on ${req.url}`);
}

const PAGE = 500;
async function listing(body, key) {
  const rows = [];
  for (let page = 1; ; page++) {
    const res = await cached('search', `${key}|${page}`, { method: 'POST', url: `${BASE}/search?pageNo=${page}&recordsPerPage=${PAGE}&sort=DATUM&sortOrder=ASC`, body: JSON.stringify(body) });
    rows.push(...(res.publication || []));
    if (page >= (res.pages || 1) || !res.publication?.length) break;
  }
  return rows;
}

function years(from, until) {
  const out = [];
  for (let y = +from.slice(0, 4); y <= +until.slice(0, 4); y++) out.push({ a: y === +from.slice(0, 4) ? from : `${y}-01-01`, b: y === +until.slice(0, 4) ? until : `${y}-12-31` });
  return out;
}

async function main() {
  for (const d of ['search', 'detail']) mkdirSync(`${CACHE}/${d}`, { recursive: true });
  const from = arg('from', '2021-01-01');
  const until = arg('until', '2024-06-30');
  const only = arg('cantons', '') ? arg('cantons', '').split(',') : null;
  const maxDetails = +arg('max-details', 1e9);

  const found = new Map();
  for (const canton of Object.values(CANTON_CODES)) {
    if (only && !only.includes(canton)) continue;
    for (const [auth, level] of Object.entries(AUTH_LEVEL)) {
      for (const { a, b } of years(from, until)) {
        const body = { stat_tm_1: a, stat_tm_2: b, type_cd_ob: 'OB02', auth_cd_ob: auth, kanton_cd_ob: canton };
        const rows = await listing(body, `${canton}|${auth}|${a}|${b}`);
        for (const r of rows) if (r.type === 'OB02' && !found.has(r.id)) found.set(r.id, { row: r, ctx: { canton, level } });
      }
    }
    console.log(`listed ${canton}: ${found.size} notices so far`);
  }

  const records = [];
  let n = 0;
  for (const { row, ctx } of found.values()) {
    let d = null;
    const wanted = !flag('no-details') && inSample(row.id);
    if (wanted && n < maxDetails) {
      n++;
      try { d = await cached('detail', String(row.id), { url: `${BASE}/detail?meldungsnummer=${row.id}` }); }
      catch (e) { console.error(`  ! ${row.id}: ${String(e.message).slice(0, 80)}`); }
      if (n % 500 === 0) console.log(`  details ${n}`);
    }
    records.push(normalizeArchive(row, ctx, d));
  }

  records.sort((a, b) => String(a.published).localeCompare(String(b.published)) || a.id.localeCompare(b.id));
  const by = (f) => records.reduce((m, r) => { const k = f(r) ?? 'n/a'; m[k] = (m[k] || 0) + 1; return m; }, {});
  const doc = {
    schema: 'evidence-layer/simap_awards_archive@1',
    generated_at: new Date().toISOString(),
    source: 'https://archive.simap.ch (public JSON interface of the archive front end, no login)',
    notice: NOTICE,
    terms: 'archive.simap.ch has no robots.txt and no terms of its own; the operator\'s general terms forbid no reading of public notices. Sequential, at most one request per second, identifying User-Agent.',
    scope: 'Award notices (type Zuschlag) of cantons, municipalities and carriers of cantonal and communal tasks on the platform before the relaunch of 2024-07-01. One record per notice (a notice with several lots is one record). The Confederation is excluded.',
    window: { from, until },
    detail_policy: `Detail read for a fixed 1-in-${SAMPLE_MOD} sample of all notices, direct or not (sha1 of the notice id, first 32 bits, modulo ${SAMPLE_MOD} = 0). Records without detail carry no value, supplier or justification (detail = false).`,
    sample_modulus: SAMPLE_MOD,
    privacy: 'Same rule as simap_awards: contact persons are not stored; a supplier name is kept only if it carries a strong marker (legal form, public body, association, foundation, joint venture); branch and agency-head segments are dropped; all others are stored without a name (kind = "nicht als juristische Person erkennbar"). Authority names are cut at the first line break and lose segments with postcodes or street numbers.',
    url_template: 'https://archive.simap.ch/detail/{id}',
    coverage: {
      records: records.length,
      with_detail: records.filter((r) => r.detail).length,
      by_canton: by((r) => r.canton), by_level: by((r) => r.level), by_procedure: by((r) => r.procedure),
      by_year: by((r) => (r.published || '').slice(0, 4)),
      with_value: records.filter((r) => r.value_chf !== null).length,
      suppliers_not_named: records.reduce((s, r) => s + r.suppliers.filter((x) => x.kind === NATURAL).length, 0),
      authority_withheld: records.filter((r) => r.authority_withheld).length,
    },
    awards: records,
  };
  const raw = JSON.stringify(doc);
  writeFileSync('public/data/simap_awards_archive.json.gz', gzipSync(raw, { level: 9 }));
  console.log(`compact json ${(raw.length / 1e6).toFixed(1)} MB; ${records.length} notices; detail ${doc.coverage.with_detail}`);
}

if (import.meta.url === `file://${process.argv[1]}`) main().catch((e) => { console.error(e); process.exit(1); });
