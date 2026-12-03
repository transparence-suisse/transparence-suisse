// Re-applies the full current privacy chain OFFLINE to the original (pre-filter) labels, so the
// committed data files follow the current rules without re-fetching. Idempotent: a second run
// changes nothing. Used for WP32 (strict positive marker policy).
//
//   node scripts/reapply_privacy.mjs --procurement=<orig procurement.json> \
//        --simap=<orig simap_awards.json.gz> --archive=<orig simap_awards_archive.json.gz> [--dry]
//
// The originals are the files before WP28 (git show 8fdd46f^1:harvest/public/data/procurement.json,
// git show 8fea351^:harvest/public/data/simap_awards*.json.gz). Rows align 1:1 with the committed
// files; year, value and object (procurement) or id (simap) are asserted.
import { readFileSync, writeFileSync } from 'node:fs';
import { gunzipSync, gzipSync } from 'node:zlib';
import { withholdNaturalPersons, PRIVACY_NOTE } from './lib/procurement_privacy.mjs';
import { scrubAuthority } from './lib/scrub.mjs';
import { supplierIdentityStrict, NATURAL } from './fetch_simap.mjs';

const arg = (n) => (process.argv.find((a) => a.startsWith(`--${n}=`)) || '').slice(n.length + 3);
const dry = process.argv.includes('--dry');

function procurement(origPath) {
  const f = 'public/data/procurement.json';
  const orig = JSON.parse(readFileSync(origPath, 'utf8')).contracts;
  const cur = JSON.parse(readFileSync(f, 'utf8'));
  if (orig.length !== cur.contracts.length) throw new Error('procurement: length differs');
  orig.forEach((o, i) => {
    const c = cur.contracts[i];
    if (o.year !== c.year || o.value_chf !== c.value_chf || o.object !== c.object) throw new Error(`procurement: misaligned at ${i}`);
  });
  const before = { withheld: cur.coverage.suppliers_withheld_contracts, chf: cur.coverage.suppliers_withheld_chf };
  const priv = withholdNaturalPersons(orig);
  cur.contracts = priv.contracts;
  cur.privacy = PRIVACY_NOTE;
  Object.assign(cur.coverage, {
    suppliers: new Set(priv.contracts.filter((c) => c.supplier).map((c) => c.supplier)).size,
    suppliers_withheld_contracts: priv.withheld,
    suppliers_withheld_chf: priv.withheld_chf,
  });
  if (!dry) writeFileSync(f, JSON.stringify(cur, null, 1));
  console.log(`procurement: withheld ${before.withheld} -> ${priv.withheld} contracts, CHF ${before.chf} -> ${priv.withheld_chf} (total CHF ${cur.coverage.total_chf}, ${(100 * priv.withheld_chf / cur.coverage.total_chf).toFixed(2)} %)`);
}

function simap(origPath, f) {
  const orig = JSON.parse(gunzipSync(readFileSync(origPath))).awards;
  const doc = JSON.parse(gunzipSync(readFileSync(f)));
  if (orig.length !== doc.awards.length) throw new Error(`${f}: length differs`);
  const rawOf = new Map(orig.map((r) => [r.id, r]));
  let authW = 0, supN = 0;
  for (const r of doc.awards) {
    const o = rawOf.get(r.id);
    if (!o) throw new Error(`${f}: id ${r.id} not in original`);
    // authority: archive labels were cut at the first line before scrubbing; the stored original
    // label is already that cut one
    const a = o.authority ? scrubAuthority(o.authority) : null;
    r.authority = a;
    if (o.authority && a === null) { r.authority_withheld = true; authW++; } else delete r.authority_withheld;
    r.suppliers = (o.suppliers || []).map((s, i) => {
      const cs = r.suppliers[i];
      const id = s.name ? supplierIdentityStrict(s.name) : { name: null, kind: NATURAL };
      return { ...cs, name: id.name, kind: id.name ? s.kind : NATURAL, canton: id.name ? s.canton ?? cs.canton : null };
    });
    supN += r.suppliers.filter((s) => s.kind === NATURAL).length;
  }
  doc.coverage.suppliers_not_named = supN;
  doc.coverage.authority_withheld = authW;
  if (!dry) writeFileSync(f, gzipSync(JSON.stringify(doc), { level: 9 }));
  console.log(`${f}: authority withheld ${authW}, suppliers not named ${supN}`);
}

if (arg('procurement')) procurement(arg('procurement'));
if (arg('simap')) simap(arg('simap'), 'public/data/simap_awards.json.gz');
if (arg('archive')) simap(arg('archive'), 'public/data/simap_awards_archive.json.gz');
