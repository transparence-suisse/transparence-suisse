// Money. The Federal Audit Office's political-finance register.
//
// Switzerland had no political-finance transparency at all until 2023. Art. 76b
// ff. BPR now requires parties to disclose annual income and every donation
// above CHF 15,000, and campaign committees spending more than CHF 50,000 to
// disclose their budget and their donors. The Audit Office publishes the
// filings — as one spreadsheet per committee per form, 1,300 of them, behind a
// JavaScript front end with no bulk export.
//
// This harvests all of them: every campaign, every actor, every disclosed
// donation, in one table. That is the money channel, and it is the one channel
// where Swiss law names the payer.
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readWorkbook } from './lib/xlsx.mjs';

const API = 'https://politikfinanzierung.efk.admin.ch';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const CACHE = 'db/finance-forms';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
mkdirSync(CACHE, { recursive: true });

const getJson = (url) => JSON.parse(execFileSync('curl', ['-sSL', '--max-time', '90', '-A', UA, '-H', 'Accept: application/json', url], { encoding: 'utf8', maxBuffer: 64e6 }));

// Excel serial dates: day 1 is 1900-01-01, and the format carries the 1900 leap
// year bug, so the epoch offset is 25569 days to the Unix epoch.
const excelDate = (v) => {
  const n = Number(v);
  if (!Number.isFinite(n) || n < 20000 || n > 80000) return null;
  return new Date(Math.round((n - 25569) * 86400000)).toISOString().slice(0, 10);
};
const money = (v) => { const n = Number(String(v).replace(/[^\d.-]/g, '')); return Number.isFinite(n) ? n : null; };

function walk(node, trail, out) {
  const label = node.label || '';
  if (node.type === 'form' && node.download_path) {
    out.push({ form: label, path: node.download_path, campaign_id: node.campaign_id, trail: [...trail] });
  }
  for (const c of node.children || []) walk(c, [...trail, { type: node.type, label }], out);
}

const registers = [
  ['party_financing', 'party_financings'],
  ['campaign_financing', 'campaign_financings'],
];
const forms = [];
for (const [kind, endpoint] of registers) {
  const tree = getJson(`${API}/api/frontend/v1/de/${endpoint}`);
  const found = [];
  for (const root of tree?.data?.tree_roots || []) walk(root, [], found);
  for (const f of found) f.register = kind;
  forms.push(...found);
  console.log(`${endpoint}: ${found.length} forms`);
}

// The four sheets are a fixed shape: natural/legal person x monetary/in-kind.
// Column positions differ between the two person types, so each is read by its
// own header rather than by index.
const SHEETS = {
  'Natürliche P. | monetär': { donor: 'natural', kind: 'monetary' },
  'Juristische P. | monetär': { donor: 'legal', kind: 'monetary' },
  'Natürliche P. | nichtmonetär': { donor: 'natural', kind: 'in_kind' },
  'Juristische P. | nichtmonetär': { donor: 'legal', kind: 'in_kind' },
};
// Exact header match first, prefix match only as a fallback. Prefix-first
// silently mapped the side-of-the-argument column ("Kampagne") onto the
// register name ("Kampagnenfinanzierung") two columns earlier, so every
// contribution came out with no side and the whole for-versus-against analysis
// reported zero campaigns.
const col = (header, ...names) => {
  const lower = header.map((h) => String(h).toLowerCase().trim());
  for (const n of names) {
    const i = lower.indexOf(n.toLowerCase());
    if (i >= 0) return i;
  }
  for (const n of names) {
    const i = lower.findIndex((h) => h.startsWith(n.toLowerCase()));
    if (i >= 0) return i;
  }
  return -1;
};

const donations = [];
// The side a committee argued for is printed only on the sheet that carries the
// context columns, and that sheet is empty whenever a committee's donors were
// all organisations — which is most of them. The side is a property of the
// COMMITTEE, not of the sheet, so it is collected per campaign id across every
// form that committee filed and backfilled afterwards. Without this, more than
// half the money in a referendum came out with no side and the for-against
// comparison was built on a quarter of the campaigns.
const positionByCampaign = new Map();
let downloaded = 0, cached = 0, empty = 0, failed = 0;
for (const [i, f] of forms.entries()) {
  const id = `${f.register}_${f.campaign_id}_${f.path.split('/').pop()}`;
  const file = `${CACHE}/${id}.xlsx`;
  try {
    if (!existsSync(file)) {
      execFileSync('curl', ['-sSL', '--max-time', '90', '-A', UA, '-o', file, `${API}${f.path}`], { stdio: ['ignore', 'pipe', 'pipe'] });
      downloaded++;
      await sleep(250);
    } else cached++;
    const sheets = readWorkbook(readFileSync(file));
    let rows = 0;
    // Only the first sheet carries the context columns — which vote, which
    // committee, and which SIDE it campaigned for. The other three repeat the
    // donor columns alone, so context is read once per form and applied to all
    // four. Without it there is no way to tell money for a proposal from money
    // against it, which is most of what this register is good for.
    let context = { campaign_title: null, position: null, actor_label: null };
    for (const sheet of sheets) {
      if (sheet.rows.length < 2) continue;
      const h = sheet.rows[0];
      const iCamp = col(h, 'Kampagnenfinanzierung', 'Parteifinanzierung');
      const iActor = col(h, 'Akteur');
      const iPos = col(h, 'Kampagne');           // exact: the side, not the register
      if (iActor < 0 && iCamp < 0) continue;
      const row = sheet.rows[1];
      context = {
        campaign_title: iCamp >= 0 ? (row[iCamp] || null) : null,
        actor_label: iActor >= 0 ? (row[iActor] || null) : null,
        position: iPos >= 0 ? (row[iPos] || null) : null,
      };
      break;
    }
    if (context.position && f.campaign_id) positionByCampaign.set(f.campaign_id, context.position);
    for (const sheet of sheets) {
      const spec = SHEETS[sheet.name];
      if (!spec || sheet.rows.length < 2) continue;
      const header = sheet.rows[0];
      const iValue = col(header, 'Wert');
      const iDate = col(header, 'Gewährungsdatum');
      const iFirm = col(header, 'Firma des Urhebers');
      const iName = col(header, 'Name des Urhebers');
      const iFirst = col(header, 'Vorname des Urhebers');
      const iPlace = col(header, 'Gemeinde des Geschäftssitzes', 'Wohnsitzgemeinde');
      const iService = col(header, 'Art der Leistung');
      if (iValue < 0) continue;
      for (const r of sheet.rows.slice(1)) {
        const value = money(r[iValue]);
        if (value === null) continue;
        donations.push({
          register: f.register,
          campaign_id: f.campaign_id ?? null,
          // Context comes from the register's own TREE, by node type, not from
          // the spreadsheet and not by position in the trail. The tree nests a
          // "campaign" node holding the side BELOW the "actor" node holding the
          // committee, so taking the last element of the trail recorded
          // "Ablehnung der Abstimmungsvorlage" as the name of the committee for
          // 748 of 2,019 contributions — every committee that opposed something
          // became one imaginary body called "Rejection".
          campaign: f.trail.find((t) => t.type === 'campaign_financing' || t.type === 'party_financing')?.label ?? null,
          actor: f.trail.find((t) => t.type === 'actor')?.label || context.actor_label || null,
          actor_category: f.trail.find((t) => t.type === 'actor_category')?.label || null,
          position: f.trail.find((t) => t.type === 'campaign')?.label || context.position || null,
          form: f.form,
          donor_type: spec.donor,
          contribution: spec.kind,
          // Organisations are named; private individuals are not.
          //
          // The statute publishes both and the Audit Office republishes both,
          // which is the legislature's judgement about disclosure at the
          // source. It is not a licence for this project to redistribute a
          // bulk, searchable list of private individuals with their home
          // municipality and the sums they gave — that is the automated
          // profiling of natural persons this project deleted its own
          // per-person score tables to avoid. A stable pseudonym keeps every
          // aggregate reproducible (counts, totals, per-campaign sums, the
          // distribution) while the names stay where the law put them, in the
          // official register linked from every page.
          donor: spec.donor === 'legal'
            ? (r[iFirm] || null)
            : (() => {
              const real = [r[iName], r[iFirst]].filter(Boolean).join(', ');
              return real ? `individual:${createHash('sha256').update(real.toLowerCase()).digest('hex').slice(0, 12)}` : null;
            })(),
          place: iPlace >= 0 ? (r[iPlace] || null) : null,
          value_chf: value,
          granted_on: iDate >= 0 ? excelDate(r[iDate]) : null,
          service: iService >= 0 ? (r[iService] || null) : null,
        });
        rows++;
      }
    }
    if (!rows) empty++;
  } catch (e) {
    failed++;
    if (failed <= 5) console.error(`  ! ${id}: ${String(e.message).slice(0, 90)}`);
  }
  if ((i + 1) % 100 === 0) process.stdout.write(`\r  ${i + 1}/${forms.length} forms · ${donations.length} rows`);
}
process.stdout.write('\n');

let backfilled = 0;
for (const d of donations) {
  if (!d.position && d.campaign_id && positionByCampaign.has(d.campaign_id)) {
    d.position = positionByCampaign.get(d.campaign_id);
    backfilled++;
  }
}
console.log(`side backfilled from the committee's other filings: ${backfilled} contributions`);

const doc = {
  schema: 'evidence-layer/finance@1',
  generated_at: new Date().toISOString(),
  natural_person_policy: 'Contributions from private individuals are kept with a stable pseudonym instead of a name. Every aggregate remains reproducible; the names are published by the Federal Audit Office at the source URL, which is the authoritative record.',
  legal_basis: 'Art. 76b ff. BPR: parties disclose annual income and every donation above CHF 15,000; campaign committees spending more than CHF 50,000 disclose their budget and their donors. In force since 2023.',
  source: API,
  coverage: {
    forms_listed: forms.length,
    downloaded_this_run: downloaded,
    served_from_cache: cached,
    forms_with_no_rows: empty,
    forms_that_failed: failed,
    disclosed_contributions: donations.length,
    total_chf: Math.round(donations.reduce((s, d) => s + d.value_chf, 0)),
  },
  donations,
};
writeFileSync('public/data/finance_disclosures.json', JSON.stringify(doc, null, 1));
console.log(`finance: ${forms.length} forms (${downloaded} downloaded, ${cached} cached, ${empty} empty, ${failed} failed)`);
console.log(`disclosed contributions: ${donations.length} · CHF ${doc.coverage.total_chf.toLocaleString('de-CH')}`);
