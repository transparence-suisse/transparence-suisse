// Prior journalism as a benchmark.
//
// A lobbying watchdog has no labelled dataset. Nobody publishes a list of
// "influence happened here", so there is nothing to train on and nothing to
// score against — which is how projects like this end up measuring whatever
// their data happens to allow and calling it a finding.
//
// The closest thing to ground truth is what reporters already proved. This file
// takes a cited corpus of established cases and asks the only question that
// matters about any detector: WOULD IT HAVE FOUND THIS?
//
// The answer is deliberately allowed to be no. A blind spot that is named,
// with the case that exposes it and the reason, is worth more than a coverage
// number — it says what to build next and it stops the project claiming a
// reach it does not have.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { sameBody } from './lib/orgmatch.mjs';

const OUT = 'public/data';
const corpus = JSON.parse(readFileSync('scripts/data/known_cases.json', 'utf8'));
const read = (f) => { try { return JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8')); } catch { return null; } };
const at = (obj, path) => path.split('.').reduce((o, k) => (o == null ? o : o[k]), obj);

function runProbe(p) {
  if (!p) return { ran: false };
  const doc = read(p.file);
  if (!doc) return { ran: true, ok: false, why: `${p.file} not present — the capability has not been run` };
  const rows = at(doc, p.path);
  if (!Array.isArray(rows)) return { ran: true, ok: false, why: `${p.file}:${p.path} is not a list` };
  if (p.expect_nonempty && !p.match) {
    // capability, NOT the case. Reported as its own status so it can never be
    // counted as a re-find again.
    return { ran: true, ok: false, capability: rows.length > 0,
      evidence: `the detector produces ${rows.length} row${rows.length === 1 ? '' : 's'}, but nothing here tests this case` };
  }
  // Organisation probes go through the project's conservative matcher, the same
  // one every register-to-register join uses, so the benchmark cannot pass on a
  // looser rule than the findings themselves.
  const hit = rows.find((r) => {
    const v = String(r?.[p.field] ?? '');
    // sameBody only. The substring fallback that used to sit here was looser
    // than the matcher the published method sentence claims is used.
    return v === p.match || sameBody(v, p.match);
  });
  return hit
    ? { ran: true, ok: true, evidence: String(hit[p.field]).slice(0, 90) }
    : { ran: true, ok: false, why: `no row in ${p.file}:${p.path} matches "${p.match}"` };
}

// A case is RE-FOUND only when the probe matched an organisation the case
// itself names. Matching a sector label ("Gesundheit") or a category field
// proves the detector runs, not that it surfaced this case — and a case naming
// no organisation cannot be re-found at all, by definition.
const namesABody = (c) => (c.organisations || []).length > 0
  && (c.probe?.field || '').toLowerCase() !== 'sector'
  && (c.organisations || []).some((o) => sameBody(o, c.probe?.match || '') || String(c.probe?.match || '') === o);

// The benchmark cannot be one fraction, and reporting it as one has now been
// wrong in both directions: inflated to 11/15 by counting capability checks as
// re-finds, then deflated to 4/15 by a denominator holding two entries that are
// not Swiss cases at all and six Swiss cases that name no organisation to look
// for. A case is only "re-findable by name" if a Swiss journalist established it
// AND named a body. The rest measure something else and are reported separately.
const FOREIGN_SOURCE = /USA TODAY|Arizona Republic|Center for Public Integrity|Global Investigative Journalism|ProPublica|OpenSecrets|Sunlight Foundation/i;
const stratumOf = (c) => {
  const src = (c.sources || []).map((x) => `${x.outlet} ${x.title || ''}`).join(' ');
  if (FOREIGN_SOURCE.test(src)) return 'imported technique — no Swiss case behind it';
  return (c.organisations || []).length ? 'Swiss case naming an organisation' : 'Swiss case naming no organisation';
};

const results = corpus.cases.map((c) => {
  const probe = runProbe(c.probe);
  let status;
  if (!c.detector) status = 'no detector';
  else if (!c.probe) status = 'detector exists, case not mechanically checkable';
  else if (probe.ok && namesABody(c)) status = 'detected';
  else if (probe.ok || probe.capability) {
    status = 'capability exists, this case not verified';
    probe.why = probe.why || (namesABody(c)
      ? 'the detector runs and produces rows, but nothing in this probe tests the documented case'
      : 'this case names no organisation to look for — or the probe matches a category label rather than a body — so the detector cannot be shown to have re-found it');
  }
  else status = 'detector exists but does not surface this case';
  return {
    id: c.id, year: c.year, technique: c.technique, stratum: stratumOf(c),
    organisations: c.organisations || [],
    detector: c.detector || null,
    status,
    evidence: probe.evidence ?? null,
    why_not: probe.why ?? null,
    known_limitation: c.known_limitation ?? null,
    period_note: c.period_note ?? null,
    sources: c.sources,
  };
});

const byStatus = {};
for (const r of results) byStatus[r.status] = (byStatus[r.status] || 0) + 1;
const techniques = {};
for (const r of results) {
  techniques[r.technique] ??= { technique: r.technique, cases: 0, covered: 0, detectors: new Set() };
  techniques[r.technique].cases++;
  if (r.status === 'detected') techniques[r.technique].covered++;
  if (r.detector) techniques[r.technique].detectors.add(r.detector);
}
const techniqueList = Object.values(techniques)
  .map((t) => ({ ...t, detectors: [...t.detectors] }))
  .sort((a, b) => (b.cases - b.covered) - (a.cases - a.covered) || a.technique.localeCompare(b.technique));

// The watchlist. Organisations that prior reporting has already placed in a
// lobbying structure are worth monitoring continuously rather than
// rediscovering: the heartbeat can say when one of them appears somewhere new.
const watchlist = [...new Set(corpus.cases.flatMap((c) => c.organisations || []))].sort()
  .map((org) => {
    const where = [];
    // Probe the FULL lists, not the top-N tables. Checking "largest suppliers"
    // reported a public-affairs agency paid CHF 4.2m by the administration as
    // absent, because it is not in the thirty largest contracts by value.
    const probes = [
      ['declared interest', 'person_interest.json', '', 'interest'],
      ['advisory board', 'advisory_bodies.json', 'findings.all_bodies', 'organisation'],
      ['group secretariat', 'group_findings.json', 'findings.secretariats_run_by_the_same_body.bodies', 'host'],
      ['federal supplier', 'procurement_findings.json', 'findings.suppliers_that_also_appear_in_an_influence_register.cases', 'supplier'],
      ['campaign funder', 'finance_findings.json', 'findings.largest_disclosing_organisations', 'organisation'],
      ['multi-channel body', 'access_map.json', 'findings.multi_channel_interest_bodies', 'organisation'],
    ];
    for (const [label, file, path, field] of probes) {
      const doc = read(file);
      const rows = doc ? (path ? at(doc, path) : doc) : null;
      if (Array.isArray(rows) && rows.some((r) => sameBody(String(r?.[field] ?? ''), org))) where.push(label);
    }
    return { organisation: org, currently_appears_as: where };
  });

const doc = {
  schema: 'evidence-layer/precedent@1',
  generated_at: new Date().toISOString(),
  what_detected_means: 'The probe matched an organisation the documented case itself names, using the project\'s conservative matcher. A probe that only shows the detector produced rows, or that matched a sector label, is reported as "capability exists, this case not verified" — it was previously counted as a re-find, which inflated this benchmark from 4 to 11.',
  how_to_read_the_benchmark: {
    why_not_one_number: 'Re-finding a case by name is only defined when a Swiss journalist established the case AND named an organisation. Two entries are imported techniques whose documented cases are American, and six Swiss entries name no body, so for eight of the fifteen a name-based re-find is not a thing that could succeed or fail. Publishing a single fraction over all fifteen was wrong in both directions.',
    the_number_that_means_something: 'Re-finds among Swiss cases that name an organisation.',
  },
  question: 'Would this watchdog have found what journalists already proved?',
  why_it_matters: corpus.why_it_exists,
  method: 'Each cited case declares the technique it exemplifies and, where one exists, the capability that ought to surface it plus a machine-checkable probe into that capability\'s published output. Organisation probes use the same conservative name matcher as every other join in the project, so the benchmark cannot pass on a looser rule than the findings do.',
  by_stratum: (() => {
    const out = {};
    for (const r of results) {
      const k = r.stratum;
      out[k] = out[k] || { cases: 0, re_found: 0 };
      out[k].cases++;
      if (r.status === 'detected') out[k].re_found++;
    }
    return out;
  })(),
  coverage: {
    cases: results.length,
    by_status: byStatus,
    techniques: techniqueList.length,
    techniques_with_no_detector: techniqueList.filter((t) => !t.detectors.length).length,
  },
  findings: {
    benchmark: results,
    by_technique: techniqueList,
    blind_spots: results.filter((r) => r.status !== 'detected'),
    watchlist,
  },
  caveats: [
    'This corpus records what was REPORTED and by whom. It asserts nothing of its own, names no individual, and is not a list of allegations — several of the cases ended with findings that no serious breach occurred.',
    'A pass means our data contains the structure the reporting described. It does not mean we would have noticed it unaided, or that we would have understood what we were looking at. Detection is not journalism.',
    'A fail is often correct behaviour. Several cases predate the data that would show them, and two rest on registers Switzerland does not keep at all — there is nothing to compute over, and saying so is the point.',
    'The corpus is small and hand-built, so the coverage share is an indication, not a measurement. It is biased towards cases that were reported, which are the cases someone happened to find.',
    'Nothing here should be read as this project claiming credit for the underlying work. Every case belongs to the reporters who did it, and every entry links to them.',
  ],
  compilation_sources: corpus.compilation_sources,
};
writeFileSync(`${OUT}/precedent.json`, JSON.stringify(doc, null, 1));
console.log(`precedent benchmark: ${results.length} documented cases`);
for (const [k, v] of Object.entries(byStatus).sort((a, b) => b[1] - a[1])) console.log(`  ${String(v).padStart(3)}  ${k}`);
console.log('\nby technique (worst covered first):');
for (const t of techniqueList) console.log(`  ${t.covered}/${t.cases}  ${t.technique.padEnd(52)} ${t.detectors.join(',') || '— no detector —'}`);
console.log('\nblind spots:');
for (const b of results.filter((r) => r.status !== 'detected')) console.log(`  ${b.id}: ${(b.known_limitation || b.why_not || '').slice(0, 110)}`);
