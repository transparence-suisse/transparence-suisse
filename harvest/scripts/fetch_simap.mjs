// Cantonal and municipal procurement: award notices (Zuschlagspublikationen)
// and direct-award notices from simap.ch, the joint platform of the
// Confederation, the cantons and the municipalities.
//
// ACCESS ROUTE (checked 2026-12-02, documented in docs/measures/simap.md):
//   - the platform's public JSON API, specified at /api/specifications/simap.yaml,
//     "open to all organizations"; search and detail endpoints work without login;
//   - robots.txt disallows only admin, account, vendor and similar paths; /api is open;
//   - the API terms ("AGB Nutzung des API") allow reading without an account, free
//     of charge for now, and commercial or other reuse, provided the data are not
//     altered and carry the notice "Dies ist keine amtliche Veröffentlichung.
//     Massgebend sind die auf der Plattform www.simap.ch veröffentlichten Daten."
//   - the platform relaunched on 1 July 2024; earlier notices are in archive.simap.ch
//     and are NOT read here.
//
// PRIVACY: contact persons (name, e-mail, phone) in the notices are never stored.
// Supplier names are stored only when identifiable as legal persons (positive rule).
//
// Polite: sequential requests, ~3 per second, identifying User-Agent, every raw
// response cached in db/simap_cache/ (gitignored) so a rerun asks nothing twice.
//
//   node scripts/fetch_simap.mjs [--from=2024-07-01] [--until=YYYY-MM-DD] [--cantons=ZH,BE] [--max-pages=N] [--max-details=N]
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { scrubAuthority } from './lib/scrub.mjs';
import { publishableSupplier } from './lib/procurement_privacy.mjs';
import { gzipSync } from 'node:zlib';

const BASE = 'https://www.simap.ch/api';
const UA = 'swiss-transparency-research/0.1 (open research, polite sequential client)';
const DELAY_MS = 330;
export const NOTICE = 'Dies ist keine amtliche Veröffentlichung. Massgebend sind die auf der Plattform www.simap.ch veröffentlichten Daten.';

export const CANTON_CODES = {
  Aargau: 'AG', 'Appenzell I.Rh.': 'AI', 'Appenzell A.Rh.': 'AR', Bern: 'BE', 'Basel-Landschaft': 'BL', 'Basel-Stadt': 'BS',
  Freiburg: 'FR', Genf: 'GE', Glarus: 'GL', Graubünden: 'GR', Jura: 'JU', Luzern: 'LU', Neuenburg: 'NE', Nidwalden: 'NW',
  Obwalden: 'OW', 'St.Gallen': 'SG', Schaffhausen: 'SH', Solothurn: 'SO', Schwyz: 'SZ', Thurgau: 'TG', Tessin: 'TI', Uri: 'UR',
  Waadt: 'VD', Wallis: 'VS', Zug: 'ZG', Zürich: 'ZH',
};
const LEVEL_BY_TYPE = { cantonal: 'cantonal', other_cantonal: 'other_cantonal', communal: 'communal', other_communal: 'other_communal' };
const AWARD_FILTERS = ['award_tender', 'award_study_contract', 'award_competition', 'direct_award'];

// ---------------------------------------------------------------- pure helpers

// POSITIVE rule: a supplier name is stored only when it is identifiable as a legal
// person. Everything else (sole proprietorships, partnerships, names that carry no
// legal form such as "BRAINWAVE", personal names) is stored as a category, not a name.
// The notice carries no UID for vendors, so a UID cannot lift this.
const L = '(?<![\\p{L}\\d])';
const R = '(?![\\p{L}\\d])';
// short legal forms are case-sensitive: "ag" or "sa" inside a word must not count
const LEGAL_SHORT = new RegExp(`${L}(?:AG|SA|S\\.A\\.|SARL|S\\.à\\.? ?r\\.?l\\.?|Sàrl|SAGL|S\\.a\\.g\\.l\\.|SRL|S\\.r\\.l\\.|SpA|S\\.p\\.A\\.|BV|B\\.V\\.|NV|N\\.V\\.|SAS|SASU|GmbH|mbH|Ltd\\.?|Inc\\.?|LLC|PLC)${R}`, 'iu');
const LEGAL_SE = /(?<![\p{L}\d])SE(?![\p{L}\d])/u;
const LEGAL_WORD = /\b(?:[\p{L}-]*genossenschaft|Coopérative|Cooperative|Cooperativa|[\p{L}-]*verein|Association|Associazione|[\p{L}-]*stiftung|Fondation|Fondazione|Aktiengesellschaft|Société anonyme|Société à responsabilité limitée|Gesellschaft mit beschränkter Haftung|Verband|Fédération|Universität|University|Université|Hochschule|Haute [ée]cole|Spital|Hôpital|Ospedale|Fédération|Federazione|Limited|Incorporated|Corporation|Versicherungs-?[Gg]esellschaft|Société d['’]assurances|Compagnie d['’]assurances?|Società d['’]assicurazion[ei])\b/iu;
const PUBLIC_BODY = /^(?:Kanton|Canton|Cantone|Kantonsspital|Gemeinde|Einwohnergemeinde|Bürgergemeinde|Schulgemeinde|Kirchgemeinde|Commune|Comune|Stadt|Ville|Città|Bund\b|Confédération|Confederazione|Schweizerische Eidgenossenschaft|Universität|Université|Università|ETH|EPFL|Empa|Eawag|Hochschule|Fachhochschule|Pädagogische Hochschule|Haute [ée]cole|Spital|Hôpital|Ospedale|Zweckverband|Gemeindeverband|Staat\b|République|Repubblica|Schweizerische Post\b|Schweizerische Bundesbahnen|SBB|CFF|FFS)/i;
// partnerships, sole traders: their name is a person's name
const VETO = /\b(?:Kollektivgesellschaft|Kommanditgesellschaft|KG|OHG|KlG|KmG|GbR|Einzelfirma|Einzelunternehmen|Inhaber(?:in)?|entreprise individuelle|ditta individuale|raison individuelle)\b|\bInh\.|e\.K\.|(?<![\p{L}])eK(?![\p{L}])/iu;
const LEGAL_ONLY = /^(?:AG|SA|S\.A\.|SARL|Sàrl|Sagl|GmbH|Srl|BV|NV|SAS|SE|Ltd\.?|Inc\.?|LLC|société coopérative|société anonyme|coopérative|Genossenschaft|Stiftung|Fondation|Verein|Association)$/iu;
// branch and agency parts: "Generalagentur Schwyz", "Agence générale de Genève", "succursale de ..."
const BRANCH = /\b(?:Generalagentur|Hauptagentur|Agentur|Agence(?:\s+générale)?|Agenzia(?:\s+generale)?|Filiale|Zweigniederlassung|Niederlassung|Succursale|Succursali?|Sede|Standort|Abteilung|Division)\b.*$/i;

export const NATURAL = 'nicht als juristische Person erkennbar';

function isLegalPerson(seg) {
  if (VETO.test(seg)) return false;
  if (LEGAL_SHORT.test(seg) || LEGAL_SE.test(seg) || LEGAL_WORD.test(seg)) return true;
  return false;
}

// Returns { name, kind }. `name` is null whenever the supplier is not identifiable as
// a legal person. Kept names lose comma segments that name a branch, an agency head
// or a person; only the company part stays.
export function supplierIdentity(raw) {
  const s = String(raw || '').replace(/\s+/g, ' ').trim();
  if (!s) return { name: null, kind: NATURAL };
  const publicBody = PUBLIC_BODY.test(s) && !VETO.test(s);
  const segs = [];
  for (const part of s.split(/\s*,\s*/)) {
    if (LEGAL_ONLY.test(part) && segs.length) segs[segs.length - 1] += ` ${part}`;
    else segs.push(part);
  }
  const kept = [];
  for (const seg of segs) {
    const company = seg.replace(BRANCH, '').replace(/[\s\-–:]+$/, '').trim();
    if (!company) continue;
    if (isLegalPerson(company)) kept.push(company);
    else if (publicBody && kept.length === 0 && seg === segs[0]) kept.push(company);
  }
  if (!kept.length) return { name: null, kind: NATURAL };
  return { name: kept.join(', '), kind: publicBody ? 'public body' : 'legal person' };
}

// STRICT POSITIVE (WP32): the legal-person test above is followed by the marker filter of the
// federal procurement list: a name without a strong marker is withheld, text after the last
// legal-form token is dropped.
export function supplierIdentityStrict(raw) {
  const id = supplierIdentity(raw);
  if (!id.name) return id;
  const name = publishableSupplier(id.name);
  return name ? { name, kind: id.kind } : { name: null, kind: NATURAL };
}

// An article citation: "Art. 21 Abs. 2 Bst. i IVöB", "art. 21 al. 2 let. e de l'AIMP",
// "art. 7 cpv. 3 lett. a) ... LCPubb", "RMP art 15 al c". The snippet runs to the next
// comma, semicolon or line break, at most 80 characters, and must carry a paragraph or
// letter marker or a statute abbreviation, so a bare "Art. 5" does not count.
const GROUND = /(?:\b[Aa]rt(?:ikel|icle|icolo)?\b\.?|§)\s*\d+[a-z]?[^\n;]{0,80}/;
const QUALIFIER = /\b(?:Abs|al|cpv|lit|let|lett|Bst|Ziff|ch|IVöB|BöB|VRöB|VöB|AIMP|LMP|CIAP|RMP|IVAP|LCPubb|LCPP|LPAPub|RLMP)\b|\b[A-ZÄÖÜ]{3,}\b/;

// The legal ground of a direct award is not a structured field; the contracting
// authority states it (if at all) in the free-text justification.
export function legalGround(text) {
  const m = GROUND.exec(String(text || ''));
  if (!m) return null;
  const parts = m[0].replace(/\s+/g, ' ').trim().split(/,\s*/);
  // "art. 7, cpv. 3, lett. a)": the marker may sit after the first comma
  const g = QUALIFIER.test(parts[0]) ? parts[0] : parts.slice(0, 3).join(', ');
  return QUALIFIER.test(g) ? g.replace(/[\s.:]+$/, '') : null;
}

export function procedureOf(processType, pubType) {
  if (pubType === 'direct_award' || processType === 'direct') return 'direct';
  return ['open', 'selective', 'invitation'].includes(processType) ? processType : 'other';
}

const num = (v) => (typeof v === 'number' && Number.isFinite(v) ? v : null);

// Reduces one publication-detail response to the stored record. Contact persons,
// e-mail, phone and street addresses are never read. `ctx` carries what the
// search that found the notice knows: canton, level, institution.
export function normalizeAward(detail, ctx) {
  const base = detail?.base || {};
  const proc = detail?.procurement || {};
  const dec = detail?.decision || {};
  const office = detail?.['project-info']?.procOfficeAddress || {};
  const pubType = detail?.type || base.type || null;
  const vendors = Array.isArray(dec.vendors) ? dec.vendors : [];
  const suppliers = vendors.map((v) => {
    const id = supplierIdentityStrict(v.vendorName);
    const p = v.price || {};
    return {
      name: id.name,
      kind: id.kind,
      canton: id.name ? v.vendorAddress?.cantonId || null : null,
      value_chf: p.currency && String(p.currency).toLowerCase() === 'chf' ? num(p.price) : null,
    };
  });
  const priced = suppliers.filter((s) => s.value_chf !== null);
  const justification = dec.awardDecisionJustification?.de || dec.awardDecisionJustification?.fr || dec.awardDecisionJustification?.it || '';
  const procedure = procedureOf(proc.processType || base.processType, pubType);
  const ground = procedure === 'direct' ? legalGround(justification) : null;
  const cpv = proc.cpvCode?.code || null;
  const rawAuthority = office.name?.de || office.name?.fr || office.name?.it || ctx.procOfficeName || null;
  return {
    id: detail?.id || base.id || null,
    project_id: base.projectId || ctx.projectId || null,
    notice_number: base.publicationNumber || null,
    procedure,
    order_type: proc.orderType || base.orderType || null,
    cpv,
    published: base.publicationDate || ctx.publicationDate || null,
    award_date: dec.awardDecisionDate || null,
    authority: scrubAuthority(rawAuthority),
    ...(rawAuthority && scrubAuthority(rawAuthority) === null ? { authority_withheld: true } : {}),
    canton: ctx.canton,
    level: ctx.level,
    value_chf: priced.length ? Math.round(priced.reduce((s, x) => s + x.value_chf, 0)) : null,
    justification_stated: procedure === 'direct' ? justification.trim().length > 0 : null,
    legal_ground: ground,
    ground_stated: procedure === 'direct' ? ground !== null : null,
    suppliers,
  };
}

// ---------------------------------------------------------------- network

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const arg = (n, d) => (process.argv.find((a) => a.startsWith(`--${n}=`)) || '').slice(n.length + 3) || d;

async function cachedGet(dir, key, url) {
  const file = `db/simap_cache/${dir}/${createHash('sha1').update(key).digest('hex')}.json`;
  if (existsSync(file)) return JSON.parse(readFileSync(file, 'utf8'));
  for (let attempt = 0; attempt < 4; attempt++) {
    await sleep(DELAY_MS * (attempt + 1));
    const r = await fetch(url, { headers: { 'User-Agent': UA, Accept: 'application/json' } });
    if (r.status === 429 || r.status >= 500) { await sleep(5000 * (attempt + 1)); continue; }
    if (!r.ok) throw new Error(`${r.status} ${url}`);
    const j = await r.json();
    writeFileSync(file, JSON.stringify(j));
    return j;
  }
  throw new Error(`gave up on ${url}`);
}

async function main() {
  mkdirSync('db/simap_cache/search', { recursive: true });
  mkdirSync('db/simap_cache/detail', { recursive: true });
  const from = arg('from', '2024-07-01');
  const until = arg('until', new Date().toISOString().slice(0, 10));
  const only = arg('cantons', '') ? arg('cantons', '').split(',') : null;
  const maxPages = +arg('max-pages', 100000);
  const maxDetails = +arg('max-details', 1e9);

  const institutions = (await cachedGet('search', 'institutions', `${BASE}/institutions/v1/institutions`)).institutions;
  const todo = [];
  for (const root of institutions.filter((i) => !i.parentInstitutionId && CANTON_CODES[i.name.de])) {
    const canton = CANTON_CODES[root.name.de];
    if (only && !only.includes(canton)) continue;
    for (const ch of institutions.filter((i) => i.parentInstitutionId === root.id)) {
      const level = LEVEL_BY_TYPE[ch.handlesProcOfficesTypes?.[0]];
      if (level) todo.push({ id: ch.id, canton, level });
    }
  }

  // 1. list every award notice per canton and level
  const found = new Map();
  for (const inst of todo) {
    for (const t of AWARD_FILTERS) {
      let last = null;
      for (let page = 0; page < maxPages; page++) {
        const q = new URLSearchParams({ issuedByOrganizations: inst.id, newestPubTypes: t, newestPublicationFrom: from, newestPublicationUntil: until });
        if (last) q.set('lastItem', last);
        const res = await cachedGet('search', `${inst.id}|${t}|${from}|${until}|${last}`, `${BASE}/publications/v2/project/project-search?${q}`);
        for (const p of res.projects || []) {
          const pubs = (p.lots?.length ? p.lots : [p]).filter((x) => x.pubType === 'award' || x.pubType === 'direct_award');
          for (const x of pubs) {
            if (!found.has(x.publicationId)) found.set(x.publicationId, { projectId: p.id, publicationDate: x.publicationDate, procOfficeName: p.procOfficeName?.de || null, canton: inst.canton, level: inst.level });
          }
        }
        last = res.pagination?.lastItem;
        if (!res.projects?.length || res.projects.length < (res.pagination?.itemsPerPage || 20) || !last) break;
      }
    }
    console.log(`listed ${inst.canton} ${inst.level}: ${found.size} notices so far`);
  }

  // 2. read the detail of every notice
  const records = [];
  let n = 0;
  for (const [pubId, ctx] of found) {
    if (n++ >= maxDetails) break;
    try {
      const d = await cachedGet('detail', pubId, `${BASE}/publications/v1/project/${ctx.projectId}/publication-details/${pubId}`);
      records.push(normalizeAward(d, ctx));
    } catch (e) { console.error(`  ! ${pubId}: ${String(e.message).slice(0, 80)}`); }
    if (n % 500 === 0) console.log(`  details ${n}/${found.size}`);
  }

  records.sort((a, b) => String(b.published).localeCompare(String(a.published)) || String(a.id).localeCompare(String(b.id)));
  const by = (f) => records.reduce((m, r) => { const k = f(r) ?? 'n/a'; m[k] = (m[k] || 0) + 1; return m; }, {});
  const doc = {
    schema: 'evidence-layer/simap_awards@1',
    generated_at: new Date().toISOString(),
    source: 'https://www.simap.ch (public API /api/publications, no login)',
    notice: NOTICE,
    terms: 'simap.ch "AGB Nutzung des API": access without account, currently free, reuse allowed, data not altered, notice above displayed.',
    legal_basis: 'Publication duty for awards and direct awards depends on the thresholds of the cantonal procurement law and the IVöB; awards below the thresholds need not be on simap.ch.',
    scope: 'Cantons, municipalities and carriers of cantonal and communal tasks (institutions under each canton in the simap institution tree); the Confederation is excluded (see procurement.json). Platform relaunched 2024-07-01; earlier notices are in archive.simap.ch and not read.',
    window: { from, until },
    privacy: 'Contact persons are not stored. A supplier name is kept only if it carries a strong marker (legal form, public body, association, foundation, joint venture); branch, contact and agency-head segments are dropped. All other suppliers are stored without a name (kind = "nicht als juristische Person erkennbar"). Notices carry no vendor UID.',
    url_template: 'https://www.simap.ch/de/project-detail/{project_id}',
    coverage: {
      records: records.length,
      by_canton: by((r) => r.canton),
      by_level: by((r) => r.level),
      by_procedure: by((r) => r.procedure),
      with_value: records.filter((r) => r.value_chf !== null).length,
      suppliers_not_named: records.reduce((s, r) => s + r.suppliers.filter((x) => x.kind === NATURAL).length, 0),
      authority_withheld: records.filter((r) => r.authority_withheld).length,
    },
    awards: records,
  };
  const raw = JSON.stringify(doc);   // compact; gzipped because the compact file is still over 8 MB
  writeFileSync('public/data/simap_awards.json.gz', gzipSync(raw, { level: 9 }));
  console.log(`compact json ${(raw.length / 1e6).toFixed(1)} MB`);
  console.log(`simap: ${records.length} notices; ${JSON.stringify(doc.coverage.by_level)}`);
}

if (import.meta.url === `file://${process.argv[1]}`) main().catch((e) => { console.error(e); process.exit(1); });
