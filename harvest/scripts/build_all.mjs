// One command that rebuilds everything, in the right order, offline.
//
// Until now there was none. Thirty npm scripts existed with no declared order
// and no entry point, so nobody — including the people who wrote it — could
// rebuild this project from scratch and check that the published site matches
// the published data. For a project whose entire claim is that its findings are
// reproducible from published data (ADR-0003), that was the worst open item on
// the list.
//
// The order is not hand-maintained, because a hand-maintained order rots. Each
// build script is read, the public/data files it READS and WRITES are
// extracted, and the scripts are topologically sorted on that graph. Add a
// script and it slots itself in.
//
// Two phases, deliberately separated:
//   HARVEST     network-bound fetch_* scripts writing into db/ and public/data.
//               Run rarely, needs the internet, not part of reproduction.
//   DERIVE      build_* scripts. Offline, deterministic, reproduces every
//               published claim from published data. This is the phase a
//               reader can run.
import { readFileSync, readdirSync, existsSync, writeFileSync, mkdirSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { layerOf, LAYERS, RETIREMENTS } from './lib/layers.mjs';

const args = new Set(process.argv.slice(2));
const HARVEST = args.has('--harvest');
const DRY = args.has('--dry-run');
const ONLY = [...args].find((a) => a.startsWith('--only='))?.slice(7) || null;

const scripts = readdirSync('scripts')
  .filter((f) => f.endsWith('.mjs') && !f.endsWith('.test.mjs'))
  // watch.mjs belongs to the harvest phase: it diffs the registers against the
  // previous run, so running it during a pure re-derivation would consume the
  // diff and report nothing. build_findings.mjs is a retired producer and
  // never runs here.
  .filter((f) => (HARVEST ? /^(fetch_|build_|watch\.)/.test(f) : /^build_/.test(f)))
  .filter((f) => f !== 'build_all.mjs' && f !== 'build_findings.mjs');

// --- what each script reads and writes -------------------------------------
// Scripts name their data files in four different ways — a literal path, a
// `${OUT}/x` template, a read('x') helper, and a bare basename — so matching one
// shape found no edges at all and the "topological" order came out alphabetical.
// Instead: every quoted string in the file whose basename is a DECLARED data
// file counts as a reference, and a reference inside a writeFileSync call is a
// write. Anything else is a read.
const KNOWN = new Set(Object.keys(LAYERS));
const nodes = new Map();
for (const f of scripts) {
  // Comments are stripped first. These files explain themselves at length and
  // name other data files in prose — the first run of this reported a
  // dependency cycle between build_findings and build_capture_history that
  // existed only in a comment. A build order derived from documentation rather
  // than from code is not a build order.
  const src = readFileSync(`scripts/${f}`, 'utf8')
    .replace(/\/\*[\s\S]*?\*\//g, ' ')
    .split('\n').map((l) => l.replace(/(^|\s)\/\/.*$/, '$1')).join('\n');
  const writes = new Set(), reads = new Set();
  for (const m of src.matchAll(/writeFileSync\s*\(([\s\S]{0,160}?)[,)]/g)) {
    for (const q of m[1].matchAll(/([a-zA-Z0-9_.]+\.(?:json|csv\.gz))/g)) if (KNOWN.has(q[1])) writes.add(q[1]);
  }
  for (const m of src.matchAll(/([a-zA-Z0-9_.]+\.(?:json|csv\.gz))/g)) if (KNOWN.has(m[1])) reads.add(m[1]);
  for (const w of writes) reads.delete(w);
  nodes.set(f, {
    reads: [...reads], writes: [...writes],
    needsHarvest: /['"`]db\//.test(src),
    network: /^fetch_/.test(f),
  });
}

// --- topological order ------------------------------------------------------
const producer = new Map();
for (const [f, n] of nodes) for (const w of n.writes) if (!producer.has(w)) producer.set(w, f);

const state = new Map();          // f -> 0 unvisited, 1 in progress, 2 done
const order = [];
const cycles = [];
function visit(f, stack = []) {
  if (state.get(f) === 2) return;
  if (state.get(f) === 1) { cycles.push([...stack, f].join(' -> ')); return; }
  state.set(f, 1);
  for (const r of nodes.get(f).reads) {
    const p = producer.get(r);
    if (p && p !== f) visit(p, [...stack, f]);
  }
  state.set(f, 2);
  order.push(f);
}
for (const f of [...nodes.keys()].sort()) visit(f);

// A script that publishes nothing is not part of publishing. build_sqlite
// spends over ten minutes writing 4.4M roll-call rows into a database export
// that no page reads and no resource declares — running it by default made the
// one-command rebuild too slow to actually use, which would have left the
// project with a rebuild command nobody runs. Exports are opt-in.
// build_sqlite writes a database export no page reads; build_local_data
// rebuilds the 4.4M-row roll-call archive, which the project retains as
// infrastructure rather than as evidence (its own analysis found 97.9% of votes
// are explained by party). Both take many minutes and neither changes a
// published claim, so --exports opts into them.
const EXPORTS = new Set(['build_sqlite.mjs', 'build_local_data.mjs']);
const WITH_EXPORTS = args.has('--exports');
const runnable = order.filter((f) => {
  if (ONLY && !f.includes(ONLY)) return false;
  if (EXPORTS.has(f) && !WITH_EXPORTS) return false;
  if (!HARVEST && nodes.get(f).needsHarvest && !existsSync('db')) return false;
  return true;
});

console.log(`${HARVEST ? 'HARVEST + DERIVE' : 'DERIVE'} — ${runnable.length} scripts in dependency order${WITH_EXPORTS ? ' (with exports)' : ''}`);
if (cycles.length) {
  console.log(`\n!! ${cycles.length} dependency cycle(s); those scripts run in name order:`);
  for (const c of [...new Set(cycles)].slice(0, 6)) console.log(`   ${c}`);
}
if (DRY) {
  for (const [i, f] of runnable.entries()) {
    const n = nodes.get(f);
    console.log(`${String(i + 1).padStart(3)}. ${f.padEnd(38)} ${n.network ? 'NET ' : '    '}${n.needsHarvest ? 'db/ ' : '    '}-> ${n.writes.map((w) => `${w}[${layerOf(w) || '?'}]`).join(' ') || '(no data file)'}`);
  }
  process.exit(0);
}

const failed = [];
const t0 = Date.now();
const sequence = ONLY ? runnable : runnable;
for (const [i, f] of sequence.entries()) {
  const label = `[${i + 1}/${sequence.length}] ${f}`;
  try {
    const t = Date.now();
    execFileSync(process.execPath, [`scripts/${f}`], { stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 64e6 });
    console.log(`  ok   ${label}  ${((Date.now() - t) / 1000).toFixed(1)}s`);
  } catch (e) {
    const msg = String(e.stderr || e.message).split('\n').filter(Boolean).slice(-1)[0] || 'failed';
    failed.push({ script: f, error: msg.slice(0, 160) });
    console.log(`  FAIL ${label}  ${msg.slice(0, 120)}`);
  }
}
// Retirement has to survive a rebuild. The scripts that produce withdrawn files
// still run — they are kept so the analysis can be re-run — so every build
// recreated them in public/data, where a static host would serve them. One of
// them carried a sentence retracted two days earlier. Sweep them out at the end
// of the run, wrapped in their notice, so "withdrawn" is a property of the
// pipeline and not of whoever last moved a file by hand.
let swept = 0;
mkdirSync('retired', { recursive: true });
for (const [file, why] of Object.entries(RETIREMENTS)) {
  const served = `public/data/${file}`;
  if (!existsSync(served)) continue;
  writeFileSync(`retired/${file}`, JSON.stringify({
    RETIRED: '2026-09-11', why,
    warning: 'This file is withdrawn. It is kept so the retraction is auditable and the analysis can be re-run, NOT as a published result.',
    withdrawn_content: JSON.parse(readFileSync(served, 'utf8')),
  }, null, 1));
  rmSync(served);
  swept++;
}
if (swept) console.log(`  swept ${swept} withdrawn file${swept === 1 ? '' : 's'} out of public/data into retired/`);

console.log(`\n${sequence.length - failed.length}/${sequence.length} succeeded in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
if (failed.length) {
  console.log('failed:');
  for (const f of failed) console.log(`  ${f.script}: ${f.error}`);
  process.exit(1);
}
