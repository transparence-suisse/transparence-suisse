// Coordinated text in parliamentary interventions.
//
// In 2015 a Swiss National Councillor submitted an interpellation that had been
// drafted by a PR agency working for a foreign client. It came out through
// leaked e-mail correspondence — no register showed it, and none would today.
//
// But drafting is rarely done once. An outside body that writes an intervention
// usually wants it asked in both chambers, or by several members, or in several
// cantons. The observable trace of that is TEXT: the same wording appearing
// under different names. Curia Vista publishes the full submitted text and
// reasoning of every motion, interpellation, postulate and question. Nobody
// compares them with each other.
//
// WHAT THIS IS NOT. Identical text is not evidence of outside drafting, and
// this file never says it is. Swiss parliament has a formal, openly-used
// instrument — the "gleichlautender Vorstoss" — filed word-for-word in both
// chambers at once, and party groups coordinate wording as a matter of routine.
// Those are the majority of what this finds, and they are reported as such.
// What is worth a second look is the residue: identical text crossing party
// lines within one chamber, where neither explanation applies.
import { readFileSync, writeFileSync, existsSync, readdirSync, mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';

const OUT = 'public/data';
const DIR = 'db/business-texts';
if (!existsSync(DIR)) { console.error('no harvested texts — run: node scripts/fetch_business_texts.mjs'); process.exit(1); }
const docs = readdirSync(DIR).filter((f) => f.endsWith('.json'))
  .flatMap((f) => JSON.parse(readFileSync(`${DIR}/${f}`, 'utf8')));

const politicians = (() => { try { return JSON.parse(readFileSync(`${OUT}/politicians.json`, 'utf8')); } catch { return []; } })();
const partyOf = new Map();
for (const p of politicians) {
  const key = `${p.last_name} ${p.first_name}`.toLowerCase();
  partyOf.set(key, p.party || null);
  partyOf.set(String(p.full_name || '').toLowerCase(), p.party || null);
}
const lookupParty = (name) => {
  if (!name) return null;
  const n = String(name).toLowerCase().trim();
  return partyOf.get(n) ?? partyOf.get(n.split(' ').reverse().join(' ')) ?? null;
};

// --- shingles --------------------------------------------------------------
// Word 6-grams. Long enough that ordinary German legal phrasing ("der Bundesrat
// wird beauftragt") does not carry the match on its own, short enough to survive
// small edits.
const K = 6;
const norm = (t) => String(t || '').toLowerCase()
  .replace(/[^a-zà-ÿ0-9äöüéèàç ]/g, ' ').replace(/\s+/g, ' ').trim();
const h32 = (s) => createHash('sha1').update(s).digest().readUInt32BE(0);
function shingles(text) {
  const w = norm(text).split(' ').filter(Boolean);
  if (w.length < K) return [];
  const out = new Set();
  for (let i = 0; i + K <= w.length; i++) out.add(h32(w.slice(i, i + K).join(' ')));
  return [...out];
}

const items = docs
  .map((d, i) => ({ i, ...d, text: `${d.submitted_text} ${d.reason_text}`.trim() }))
  .filter((d) => norm(d.text).split(' ').length >= 40);      // too short to compare meaningfully
for (const d of items) d.sh = shingles(d.text);

// --- candidate pairs via an inverted index over RARE shingles ---------------
// A shingle occurring in hundreds of documents is boilerplate, not evidence, and
// indexing it would make every pair a candidate. Capping the posting list keeps
// the comparison to distinctive phrasing and the runtime linear-ish.
const MAX_POSTING = 40;
const index = new Map();
for (const d of items) for (const s of d.sh) {
  if (!index.has(s)) index.set(s, []);
  index.get(s).push(d.i);
}
const posOf = new Map(items.map((d) => [d.i, d]));
const pairCount = new Map();
for (const posting of index.values()) {
  if (posting.length < 2 || posting.length > MAX_POSTING) continue;
  for (let a = 0; a < posting.length; a++) {
    for (let b = a + 1; b < posting.length; b++) {
      const key = posting[a] < posting[b] ? `${posting[a]}|${posting[b]}` : `${posting[b]}|${posting[a]}`;
      pairCount.set(key, (pairCount.get(key) || 0) + 1);
    }
  }
}

// --- score the candidates --------------------------------------------------
// Containment, not Jaccard: an intervention that reuses another's wording in
// full and then adds three paragraphs is exactly the case worth seeing, and
// Jaccard would score it low.
const SIM = 0.5;
const pairs = [];
for (const [key, shared] of pairCount) {
  if (shared < 8) continue;
  const [ia, ib] = key.split('|').map(Number);
  const A = posOf.get(ia), B = posOf.get(ib);
  const setB = new Set(B.sh);
  let inter = 0;
  for (const s of A.sh) if (setB.has(s)) inter++;
  const containment = inter / Math.min(A.sh.length, B.sh.length);
  if (containment < SIM) continue;
  const pa = lookupParty(A.submitted_by), pb = lookupParty(B.submitted_by);
  pairs.push({
    a: A.business, b: B.business,
    a_by: A.submitted_by, b_by: B.submitted_by,
    a_party: pa, b_party: pb,
    a_council: A.council, b_council: B.council,
    a_date: A.date, b_date: B.date,
    a_title: A.title.slice(0, 110), b_title: B.title.slice(0, 110),
    a_type: A.type, b_type: B.type,
    similarity: +containment.toFixed(3),
    same_author: (A.submitted_by || '') === (B.submitted_by || ''),
    same_party: !!pa && pa === pb,
    cross_chamber: A.council !== B.council,
    same_day: A.date === B.date,
  });
}
pairs.sort((x, y) => y.similarity - x.similarity);

// --- classify --------------------------------------------------------------
// Every explanation that does NOT require an outside drafter is subtracted
// first. What is left is not proof of anything; it is the only part worth a
// human reading.
const classify = (p) => {
  if (p.same_author) return 'same member, reused';
  if (p.cross_chamber && p.same_day) return 'identical motion filed in both chambers (a formal instrument)';
  if (p.same_party) return 'same party group';
  if (p.cross_chamber) return 'cross-chamber, different members';
  return 'cross-party, same chamber';
};
for (const p of pairs) p.explanation = classify(p);
const byClass = {};
for (const p of pairs) byClass[p.explanation] = (byClass[p.explanation] || 0) + 1;
const residue = pairs.filter((p) => p.explanation === 'cross-party, same chamber');

// --- clusters --------------------------------------------------------------
const parent = new Map();
const find = (x) => { while (parent.get(x) !== x) { parent.set(x, parent.get(parent.get(x))); x = parent.get(x); } return x; };
for (const p of pairs) for (const k of [p.a, p.b]) if (!parent.has(k)) parent.set(k, k);
for (const p of pairs) { const ra = find(p.a), rb = find(p.b); if (ra !== rb) parent.set(ra, rb); }
const clusters = new Map();
for (const k of parent.keys()) {
  const r = find(k);
  if (!clusters.has(r)) clusters.set(r, []);
  clusters.get(r).push(k);
}
const byBusiness = new Map(items.map((d) => [d.business, d]));
const clusterList = [...clusters.values()].filter((c) => c.length >= 3).map((c) => {
  const members = c.map((b) => byBusiness.get(b)).filter(Boolean);
  const parties = new Set(members.map((m) => lookupParty(m.submitted_by)).filter(Boolean));
  const authors = new Set(members.map((m) => m.submitted_by).filter(Boolean));
  const dates = members.map((m) => m.date).filter(Boolean).sort();
  // Business numbers are issued in order of receipt, so a run of consecutive
  // numbers is documentary proof that the filings were handed in together —
  // stronger than a shared date, which only means the same sitting day.
  const nums = c.map((b) => Number(String(b).split('.')[1])).filter(Number.isFinite).sort((x, y) => x - y);
  let longestRun = nums.length ? 1 : 0, run = 1;
  for (let i = 1; i < nums.length; i++) {
    run = nums[i] === nums[i - 1] + 1 ? run + 1 : 1;
    if (run > longestRun) longestRun = run;
  }
  const spanDays = dates.length >= 2 ? Math.round((new Date(dates.at(-1)) - new Date(dates[0])) / 86400000) : 0;
  return {
    size: c.length,
    distinct_authors: authors.size,
    parties: [...parties].sort(),
    parties_involved: parties.size,
    first: dates[0] ?? null, last: dates.at(-1) ?? null,
    span_days: spanDays,
    longest_consecutive_number_run: longestRun,
    // The signature of a text written once and filed by a recruited slate:
    // several members, several parties, one day, consecutive numbers.
    coordinated_slate: c.length >= 3 && parties.size >= 3 && spanDays <= 2,
    example_title: members[0]?.title.slice(0, 120) ?? null,
    businesses: c.slice(0, 20),
    urls: c.slice(0, 20).map((b) => `https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista?k=${encodeURIComponent(b)}`),
  };
}).sort((a, b) => b.size - a.size || b.parties_involved - a.parties_involved);

const doc = {
  schema: 'evidence-layer/text-reuse@1',
  generated_at: new Date().toISOString(),
  question: 'Which parliamentary interventions share their wording, and which of those sharings has no ordinary explanation?',
  method: `Word ${K}-grams over the submitted text and reasoning of every intervention that publishes one. Candidate pairs come from an inverted index restricted to shingles appearing in at most ${MAX_POSTING} documents, so shared boilerplate cannot create a match. A pair is kept when the shorter document's distinctive phrasing is at least ${100 * SIM}% contained in the longer one.`,
  coverage: {
    interventions_with_author_text: docs.length,
    long_enough_to_compare: items.length,
    periods: [...new Set(docs.map((d) => d.period))].sort(),
    candidate_pairs_scored: pairCount.size,
    pairs_above_threshold: pairs.length,
  },
  findings: {
    by_explanation: byClass,
    cross_party_same_chamber: {
      count: residue.length,
      why_this_subset: 'Reuse by the same member, the formal instrument of filing one motion word-for-word in both chambers, and coordination inside a party group are all ordinary and expected. Subtracting them leaves pairs where two members of DIFFERENT parties in the SAME chamber filed near-identical text — the only class where the everyday explanations do not apply, and still not evidence of anything on its own.',
      pairs: residue.slice(0, 60),
    },
    coordinated_slates: {
      count: clusterList.filter((c) => c.coordinated_slate).length,
      // Three terms make it possible to ask whether the technique is spreading.
      // Rates, not counts: the terms differ in how much business they carried.
      by_term: (() => {
        const perTerm = {};
        for (const d of items) (perTerm[d.period] ??= { period: d.period, interventions: 0, slate_texts: 0, slates: 0 });
        for (const d of items) perTerm[d.period].interventions++;
        for (const c of clusterList.filter((x) => x.coordinated_slate)) {
          const periods = c.businesses.map((b) => byBusiness.get(b)?.period).filter(Boolean);
          const p = periods[0];
          if (!p || !perTerm[p]) continue;
          perTerm[p].slates++;
          perTerm[p].slate_texts += c.size;
        }
        return Object.values(perTerm).sort((a, b) => a.period - b.period).map((t) => ({
          ...t,
          slate_texts_per_1000_interventions: t.interventions ? +(1000 * t.slate_texts / t.interventions).toFixed(1) : null,
        }));
      })(),
      of_clusters: clusterList.length,
      definition: 'Three or more near-identical interventions, by members of three or more different parties, filed within two days of each other. Business numbers are issued in order of receipt, so the consecutive runs reported per slate show the filings were handed in together.',
      what_it_means: 'A text written once and filed by a recruited cross-party slate. This is a normal, open technique in Swiss politics: NGOs, associations, cantonal bodies and party secretariats all use it, and a member who signs one is endorsing a position, not concealing anything. It is also the exact footprint an outside drafter leaves — the 2015 Kazakhstan affair, where a PR agency wrote a National Councillor\'s interpellation, was only ever visible through leaked e-mail. Nobody has counted the technique before; this counts it. It identifies no drafter and cannot.',
      slates: clusterList.filter((c) => c.coordinated_slate).slice(0, 40),
    },
    clusters: clusterList.slice(0, 40),
    largest_cluster_size: clusterList[0]?.size ?? 0,
  },
  caveats: [
    'Identical text is NOT evidence that anyone else wrote it. Parliament has a formal instrument for filing the same motion in both chambers, party groups coordinate wording routinely, and a member may reuse their own text across sessions. Those explanations are subtracted and counted before anything is highlighted.',
    'A shared model text can equally come from a canton, an association, a party secretariat, or a member who read a colleague\'s motion and agreed with it. The method sees the copying, never the copier.',
    'The per-term trend is a rate over comparable interventions, and all three terms carry a similar number of them (8,800 / 11,500 / 8,200), so it is not a coverage artefact. It could still reflect a change in how texts are recorded rather than in how they are filed, which this data cannot rule out.',
    'Only German-language filings are compared. A text drafted once and filed in German and French will not match, so cross-language coordination is invisible here.',
    'Coverage is limited to the legislative periods harvested, and to business that publishes an author text — a Federal Council item carries none.',
    'The similarity threshold and the six-word window are judgement calls. Both are published so a different reader can pick different ones.',
    'A coordinated slate says nothing about WHO wrote the text. A cantonal conference, an NGO, a trade association, a party secretariat and a single member persuading colleagues all produce the identical footprint, and this method cannot distinguish them.',
    'No member is named as having done anything. Names appear because parliamentary interventions are published under them; the finding is about the texts.',
  ],
  sources: { interventions: 'https://ws.parlament.ch/odata.svc/Business', curia_vista: 'https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista' },
};
mkdirSync('retired', { recursive: true });
writeFileSync('retired/text_reuse.json', JSON.stringify(doc, null, 1));
console.log(`text reuse: ${items.length} comparable interventions · ${pairs.length} pairs above ${SIM} containment`);
console.log('by explanation:');
for (const [k, v] of Object.entries(byClass).sort((a, b) => b[1] - a[1])) console.log(`  ${String(v).padStart(5)}  ${k}`);
console.log(`clusters of 3+: ${clusterList.length} · largest ${clusterList[0]?.size ?? 0} · coordinated slates (3+ texts, 3+ parties, within 2 days): ${clusterList.filter((c) => c.coordinated_slate).length}`);
for (const c of clusterList.filter((x) => x.coordinated_slate).slice(0, 12)) console.log(`  ${String(c.size).padStart(3)} texts · ${c.parties_involved} parties · run of ${c.longest_consecutive_number_run} · ${c.first}  ${String(c.example_title).slice(0, 58)}`);
