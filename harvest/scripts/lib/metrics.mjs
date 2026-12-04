// Pure, dependency-free metric/classification helpers shared by the generator
// (build_local_data.mjs) and its unit tests. Keeping them here makes the
// generator's logic testable without running the full ETL.

// Bill → sector keyword classifier. Specific sectors are listed BEFORE the
// generic 'Wirtschaft' so e.g. the Schwerverkehrsabgabe (LSVA) classifies as
// Verkehr, not Wirtschaft.
export const SECTOR_KW = {
  'Gesundheit': ['gesundheit', 'kranken', 'medizin', 'spital', 'pflege', 'patient', 'arznei', 'medizinal', 'pharma', 'tarmed', 'krankenkasse'],
  'Soziale Sicherheit': ['ahv', ' iv ', 'rente', 'sozial', 'existenzsicher', 'armut', 'vorsorge', 'ergänzungsleist', 'familienzulag'],
  'Umwelt': ['umwelt', 'klima', 'natur', 'wolf', 'jagd', 'biodivers', 'gewässer', 'pfas', 'abfall'],
  'Energie': ['energie', 'strom', 'atom', 'solar', 'wasserkraft', 'co2', 'elektriz', 'kernkraft'],
  'Verkehr': ['verkehr', 'strasse', 'bahn', ' sbb', 'autobahn', 'mobilität', 'luftfahrt', 'flug', 'nationalstrass', 'lsva'],
  'Landwirtschaft': ['landwirt', 'bauer', 'agrar', 'lebensmittel', 'tierhalt', 'milch'],
  'Sicherheit': ['armee', 'militär', 'kriegsmaterial', 'waffen', 'asyl', 'migration', 'polizei', 'katastroph', 'nachrichtendienst', 'grenz'],
  'Aussenpolitik': ['aussen', 'völkerrecht', 'sanktion', ' uno', 'international', 'annexion', 'gaststaat', 'freihandel'],
  'Bildung': ['bildung', 'schul', 'univers', 'forschung', 'lehre', 'student', 'berufsbild'],
  'Kultur': ['kultur', 'medien', 'film', 'sprach'],
  'Kommunikation': ['telekom', ' post', 'digital', 'daten', 'internet', 'fernmelde'],
  'Wirtschaft': ['wirtschaft', 'unternehm', 'steuer', 'wettbewerb', 'investit', 'handel', 'gewerbe', 'finanzplatz', 'bank', 'mehrwertsteuer', 'verrechnungssteuer'],
};

export function classifyBill(title) {
  const t = ' ' + String(title).toLowerCase();
  for (const [sec, kws] of Object.entries(SECTOR_KW)) if (kws.some((k) => t.includes(k))) return sec;
  return null;
}

/**
 * Classify with reviewed overrides taking precedence over the heuristic.
 * `overrides` maps TRIMMED title → sector|null. An explicit null means
 * "reviewed: outside the sector taxonomy" and wins over the heuristic —
 * hence the hasOwnProperty check rather than a truthiness one.
 */
export function classifyBillCached(title, overrides) {
  const key = String(title ?? '').trim();
  if (overrides && Object.prototype.hasOwnProperty.call(overrides, key)) return overrides[key];
  return classifyBill(title);
}

// Paid register ties per member, grouped by policy sector: personNumber -> Map(sector -> [row]).
// Unpaid ties and interests no sector matches are left out. Shared by the rapporteur and disclosure
// producers so both measures classify ties the same way.
export function paidTiesBySector(register, overrides) {
  const out = new Map();
  for (const r of register) {
    if (!r.paid) continue;
    const sec = classifyBillCached(r.interest, overrides);
    if (!sec) continue;
    if (!out.has(r.person_number)) out.set(r.person_number, new Map());
    const m = out.get(r.person_number);
    if (!m.has(sec)) m.set(sec, []);
    m.get(sec).push(r);
  }
  return out;
}

// Party label → enum code. Matches distinctive name keywords, NOT the 2-letter
// code as a substring ("sp" would wrongly match inside "VolkSPartei").
export const PARTY_KEYWORDS = [
  ['sozialdemokratische', 'SP'], ['parti socialiste', 'SP'],
  ['evangelische volkspartei', 'EVP'],
  ['schweizerische volkspartei', 'SVP'], ['union démocratique du centre', 'SVP'],
  ['grünliberale', 'GLP'], ["vert'libér", 'GLP'],
  ['grüne', 'GPS'], ['les vert', 'GPS'],
  ['eidgenössisch-demokratische', 'EDU'],
  ['die mitte', 'Mitte'], ['le centre', 'Mitte'],
  ['fdp', 'FDP'], ['liberalen', 'FDP'], ['libéraux-radicaux', 'FDP'],
  ['lega dei', 'Lega'],
  ['mouvement citoyens', 'MCG'],
  ['partei der arbeit', 'PdA'], ['parti du travail', 'PdA'],
];

export function matchParty(label) {
  const l = String(label).toLowerCase();
  for (const [kw, code] of PARTY_KEYWORDS) if (l.includes(kw)) return code;
  return null;
}

/** Fraction of YES/NO votes that went the majority way (0–1). */
export function cohesion(yes, no) {
  const t = yes + no;
  return t > 0 ? Math.max(yes, no) / t : 0;
}

/**
 * Normalize a committee name to a chamber-agnostic "domain" key, so a Lobbywatch
 * interest-group committee ("…Nationalrat") joins to a parliament committee
 * regardless of chamber/accents/punctuation. This is the join key behind the
 * captured-committee, Sankey and structural-conflict insights.
 */
export function committeeDomain(name) {
  return String(name || '')
    .replace(/\s*(Nationalrat|Ständerat|Staenderat)\s*$/i, '')
    .normalize('NFD').replace(/[̀-ͯ]/g, '')
    .toLowerCase().replace(/[^a-z]/g, '');
}

/** Party majority on a vote from its YES/NO tally (ties resolve to YES). */
export function partyMajority(yes, no) {
  return yes >= no ? 'YES' : 'NO';
}

/**
 * Hypergeometric upper tail P(X >= k): drawing n members from a population of
 * N (of which K carry the trait), how often do you get k or more carriers?
 * The exact test for committee-enrichment findings — no simulation needed.
 */
export function hypergeomTail(k, N, K, n) {
  if (k <= 0) return 1;
  const lnF = [0];
  for (let i = 1; i <= N; i++) lnF[i] = lnF[i - 1] + Math.log(i);
  const lnC = (a, b) => (b < 0 || b > a) ? -Infinity : lnF[a] - lnF[b] - lnF[a - b];
  let p = 0;
  for (let i = k; i <= Math.min(K, n); i++) {
    p += Math.exp(lnC(K, i) + lnC(N - K, n - i) - lnC(N, n));
  }
  return Math.min(1, p);
}

/**
 * Crude strength label for a bloc finding, from its sample sizes. NOT a
 * significance test (that's a separate permutation step) — just a guard against
 * over-reading findings built on a handful of MPs or bills. Publishable findings
 * must still carry their caveats.
 */
export function findingStrength(tiedMps, bills) {
  if (tiedMps >= 8 && bills >= 20) return 'moderate';
  if (tiedMps >= 5 && bills >= 10) return 'tentative';
  return 'weak';
}
