// The interest network, seen through the people who sit in it.
//
// Every declaration in the register of interests is an edge between a
// parliamentarian and an organisation. Collapse the people out of it and you
// get a second graph: two organisations are connected when the same member sits
// in both. That graph is not published anywhere, and it answers a question the
// register cannot — whether Swiss interest organisations form separate islands
// or one connected structure.
//
// This is deliberately organisation-level. An earlier version of this project
// published per-person network scores and they were deleted: ranking named
// individuals by a centrality metric is a verdict dressed as arithmetic, and it
// fails the standard this project applies to naming. Describing the shape of
// the organisational graph needs no names at all.
import { readFileSync, writeFileSync } from 'node:fs';
import { classifyBillCached } from './lib/metrics.mjs';
import { norm } from './lib/orgmatch.mjs';

const OUT = 'public/data';
const register = JSON.parse(readFileSync(`${OUT}/person_interest.json`, 'utf8'));
const overrides = JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8')).sectors;

// --- build the bipartite edges --------------------------------------------
// Two projections, because they answer different questions. ALL declarations
// includes honorary and associative roles, which in Switzerland means charity
// boards and sports foundations; PAID includes only mandates the register flags
// as remunerated. The first describes civic life, the second describes an
// economic relationship, and mixing them produced a network whose central node
// was a paraplegic-care foundation.
// Exact-normalised merging only. The register spells the same body two ways
// ("IG Biomedizinische Forschung" / "IG biomedizinische Forschung") and a
// trailing head-office city turns one node into two. Case, punctuation and a
// trailing address are safe to collapse; anything beyond that is a judgement
// about identity, and making judgements inside a graph would let one wrong
// merge propagate through every component and every bridge. The residual
// fragmentation stays, and stays disclosed.
const display = new Map();          // canonical key -> the spelling to show
function canonical(raw) {
  const k = norm(raw);
  if (!k) return null;
  const cur = display.get(k);
  if (!cur || raw.length < cur.length) display.set(k, raw.trim());
  return k;
}

function project(rows) {
  const orgsOf = new Map(), membersOf = new Map();
  for (const r of rows) {
    const org = canonical(String(r.interest || '').trim());
    if (!org || org.length < 3) continue;
    if (!orgsOf.has(r.person_number)) orgsOf.set(r.person_number, new Set());
    orgsOf.get(r.person_number).add(org);
    if (!membersOf.has(org)) membersOf.set(org, new Set());
    membersOf.get(org).add(r.person_number);
  }
  const adj = new Map();
  const link = (a, b) => { if (!adj.has(a)) adj.set(a, new Set()); adj.get(a).add(b); };
  for (const orgs of orgsOf.values()) {
    const list = [...orgs];
    for (let i = 0; i < list.length; i++) {
      for (let j = i + 1; j < list.length; j++) { link(list[i], list[j]); link(list[j], list[i]); }
    }
  }
  for (const org of membersOf.keys()) if (!adj.has(org)) adj.set(org, new Set());
  return { orgsOf, membersOf, adj };
}

const paidOrgs = new Set(register.filter((r) => r.paid).map((r) => canonical(String(r.interest || '').trim())).filter(Boolean));

// --- connected components --------------------------------------------------
function componentsOf(adj) {
  const seen = new Set(), out = [];
  for (const start of adj.keys()) {
    if (seen.has(start)) continue;
    const stack = [start], comp = [];
    seen.add(start);
    while (stack.length) {
      const v = stack.pop();
      comp.push(v);
      for (const w of adj.get(v) || []) if (!seen.has(w)) { seen.add(w); stack.push(w); }
    }
    out.push(comp);
  }
  return out.sort((a, b) => b.length - a.length);
}

// --- articulation points: the organisations holding the graph together -----
// Standard Hopcroft-Tarjan, iterative so a large component cannot blow the
// stack. An articulation point is a body whose removal splits the network into
// pieces — the structural sense of "bridge", and a property of the graph rather
// than a score attached to anyone.
function articulationPoints(nodes, adj) {
  const disc = new Map(), low = new Map(), parent = new Map(), aps = new Set();
  let timer = 0;
  for (const root of nodes) {
    if (disc.has(root)) continue;
    let rootChildren = 0;
    const stack = [[root, (adj.get(root) || new Set()).values()]];
    disc.set(root, ++timer); low.set(root, timer);
    while (stack.length) {
      const [v, it] = stack[stack.length - 1];
      const next = it.next();
      if (next.done) {
        stack.pop();
        const p = parent.get(v);
        if (p !== undefined) {
          low.set(p, Math.min(low.get(p), low.get(v)));
          if (p !== root && low.get(v) >= disc.get(p)) aps.add(p);
          if (p === root) rootChildren++;
        }
        continue;
      }
      const w = next.value;
      if (!disc.has(w)) {
        parent.set(w, v);
        disc.set(w, ++timer); low.set(w, timer);
        stack.push([w, (adj.get(w) || new Set()).values()]);
      } else if (w !== parent.get(v)) {
        low.set(v, Math.min(low.get(v), disc.get(w)));
      }
    }
    if (rootChildren > 1) aps.add(root);
  }
  return aps;
}

const sectorOf = new Map();
const sectorFor = (org) => {
  if (!sectorOf.has(org)) sectorOf.set(org, classifyBillCached(org, overrides));
  return sectorOf.get(org);
};

function analyse(rows, label) {
  const { orgsOf, membersOf, adj } = project(rows);
  const comps = componentsOf(adj);
  const giant = comps[0] || [];
  const aps = articulationPoints(giant, adj);
  const bridges = [...aps].map((org) => {
    const s = new Set();
    for (const n of adj.get(org) || []) { const c = sectorFor(n); if (c) s.add(c); }
    return {
      organisation: display.get(org) || org,
      paid_by_someone: paidOrgs.has(org),
      members_declaring_it: membersOf.get(org)?.size || 0,
      connected_organisations: (adj.get(org) || new Set()).size,
      sectors_it_connects: [...s].sort(),
      sector_count: s.size,
    };
  }).sort((a, b) => b.sector_count - a.sector_count || b.connected_organisations - a.connected_organisations);
  const degrees = [...adj.values()].map((n) => n.size).sort((a, b) => a - b);
  return {
    projection: label,
    organisations: adj.size,
    members: orgsOf.size,
    links: [...adj.values()].reduce((t, n) => t + n.size, 0) / 2,
    median_links_per_organisation: degrees[degrees.length >> 1] ?? null,
    components: comps.length,
    largest_component: giant.length,
    share_in_largest_component: adj.size ? +(giant.length / adj.size).toFixed(3) : null,
    isolated_organisations: comps.filter((c) => c.length === 1).length,
    component_size_distribution: comps.slice(0, 12).map((c) => c.length),
    bridge_organisations: aps.size,
    top_bridges: bridges.slice(0, 25),
  };
}

const all = analyse(register, 'all declarations');
const paid = analyse(register.filter((r) => r.paid), 'paid declarations only');
const { orgsOf } = project(register);

// --- how many sectors does one body's co-membership span? -------------------
// --- members bridging sectors ----------------------------------------------
// A count of declarations, not a ranking of people: the number is published
// as a distribution, and the individuals are not listed.
const sectorSpan = [];
for (const [, orgs] of orgsOf) {
  const s = new Set();
  for (const o of orgs) { const c = sectorFor(o); if (c) s.add(c); }
  sectorSpan.push(s.size);
}
const spanDist = {};
for (const n of sectorSpan) spanDist[n] = (spanDist[n] || 0) + 1;

const doc = {
  schema: 'evidence-layer/interlocks@2',
  generated_at: new Date().toISOString(),
  question: 'Do Swiss interest organisations form separate islands, or one connected structure?',
  method: 'Two organisations are linked when the same parliamentarian declares both in the official register of interests. Components and articulation points are computed on that projection, twice: over all declarations, and over paid declarations only. Organisation-level throughout: no person is scored or ranked.',
  coverage: {
    declarations: register.length,
    paid_declarations: register.filter((r) => r.paid).length,
    members_with_at_least_one_declaration: orgsOf.size,
  },
  findings: {
    all_declarations: all,
    paid_only: paid,
    what_the_two_show: 'Including honorary and associative roles, the network is held together by charities, sports and cultural foundations — the civic life of a militia parliament, not its economy. Restricting to paid mandates changes both the size of the connected core and which bodies bridge it. The paid projection is the one to read for questions about economic interest; the full one for questions about how much of parliament\'s associative life is shared.',
    members_by_number_of_sectors_declared: {
      distribution: spanDist,
      note: 'How many distinct policy sectors a single member\'s declarations span. Published as a distribution; the individuals behind it are not listed, because a count of mandates is not a finding about a person.',
    },
  },
  caveats: [
    'A shared member is not a relationship between two organisations. Two bodies linked here may have nothing to do with each other beyond one person sitting in both, which in a militia parliament is unremarkable.',
    'The register is a snapshot of current declarations, so the graph has no time dimension: a link means "one sitting member declares both today", never "these bodies have worked together".',
    'Organisation names are merged only where they normalise to the same string — case, punctuation and a trailing head-office address. Anything beyond that is a judgement about identity, and inside a graph one wrong merge propagates through every component and every bridge, so it is not attempted. A body declared under two genuinely different spellings is still two nodes, which fragments the graph and makes every connected share a floor.',
    'Articulation points are sensitive to exactly that fragmentation: a body that looks like a bridge may simply be the only spelling that happens to join two clusters.',
    'The two projections are not comparable in size. Restricting to paid mandates removes most declarations, so a smaller connected core is arithmetic before it is anything else.',
    'Nothing here is a finding about any member. Per-person network scores were computed in an earlier version of this project and deleted: ranking named individuals by a centrality metric is a verdict dressed as arithmetic.',
  ],
  sources: { register: 'https://ws.parlament.ch/odata.svc/PersonInterest' },
};
writeFileSync(`${OUT}/interlocks.json`, JSON.stringify(doc, null, 1));
for (const p of [all, paid]) {
  console.log(`\n[${p.projection}] ${p.organisations} organisations · ${p.links} links · ${p.members} members`);
  console.log(`  components ${p.components} · largest ${p.largest_component} (${(100 * p.share_in_largest_component).toFixed(1)}%) · isolated ${p.isolated_organisations} · bridges ${p.bridge_organisations}`);
  for (const b of p.top_bridges.slice(0, 8)) console.log(`   ${b.sector_count} sectors · ${String(b.connected_organisations).padStart(3)} links · ${b.paid_by_someone ? 'PAID' : '    '} ${b.organisation.slice(0, 50)}`);
}
console.log('\nsector span of members:', JSON.stringify(spanDist));
