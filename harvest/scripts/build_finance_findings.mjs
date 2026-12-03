// What the political-finance register says once it is one table.
//
// Switzerland had no federal political-finance transparency until 2023. The
// rules that now exist (Art. 76b ff. BPR) are narrow — CHF 15,000 for a
// donation, CHF 50,000 before a campaign committee must report at all, no
// cantonal coverage, no obligation on anyone who spends less — and the
// disclosures are published as thirteen hundred separate spreadsheets. Nobody
// adds them up.
//
// Three things become visible when you do:
//   1. How concentrated campaign money is — how much comes from how few.
//   2. How lopsided it is: money for a proposal against money opposing it.
//   3. Who the recurring funders are.
//
// Naming: legal persons are named, because they are organisations acting
// politically and the register exists to say so. Natural persons are counted
// and never named on the site, even though the statute publishes them — the
// register's threshold is the legislature's judgement about disclosure, not a
// licence for this project to build a searchable profile of private
// individuals.
import { readFileSync, writeFileSync } from 'node:fs';
import { norm } from './lib/orgmatch.mjs';

const OUT = 'public/data';
const src = JSON.parse(readFileSync(`${OUT}/finance_disclosures.json`, 'utf8'));
const rows = src.donations || [];

const chf = (n) => Math.round(n);
const sum = (a) => a.reduce((s, x) => s + (x.value_chf || 0), 0);

// --- census ----------------------------------------------------------------
const byRegister = {};
for (const r of rows) {
  const k = r.register;
  (byRegister[k] ??= { register: k, contributions: 0, chf: 0, legal: 0, natural: 0, in_kind: 0 });
  const e = byRegister[k];
  e.contributions++; e.chf += r.value_chf;
  if (r.donor_type === 'legal') e.legal++; else e.natural++;
  if (r.contribution === 'in_kind') e.in_kind++;
}
for (const e of Object.values(byRegister)) e.chf = chf(e.chf);

// --- per campaign ----------------------------------------------------------
const SIDE = (p) => {
  const s = String(p || '').toLowerCase();
  if (/annahme|befürwort|oui|accepta|favore/.test(s)) return 'for';
  if (/ablehnung|abgelehnt|non|rejet|contro/.test(s)) return 'against';
  return null;
};
const campaigns = new Map();
for (const r of rows) {
  const k = r.campaign || '(unattributed)';
  if (!campaigns.has(k)) campaigns.set(k, { campaign: k, register: r.register, contributions: 0, chf: 0, for_chf: 0, against_chf: 0, unsided_chf: 0, donors: new Map() });
  const c = campaigns.get(k);
  c.contributions++; c.chf += r.value_chf;
  const side = SIDE(r.position);
  if (side === 'for') c.for_chf += r.value_chf;
  else if (side === 'against') c.against_chf += r.value_chf;
  else c.unsided_chf += r.value_chf;
  if (r.donor_type === 'legal' && r.donor) c.donors.set(r.donor, (c.donors.get(r.donor) || 0) + r.value_chf);
}

// Concentration: the share of a campaign's disclosed money coming from its
// three largest contributions. Computed over ALL contributions including
// natural persons, because the question is how few people fund a campaign, not
// how few companies.
const perCampaignRows = new Map();
for (const r of rows) {
  const k = r.campaign || '(unattributed)';
  if (!perCampaignRows.has(k)) perCampaignRows.set(k, []);
  perCampaignRows.get(k).push(r.value_chf);
}
const campaignList = [...campaigns.values()].map((c) => {
  const values = (perCampaignRows.get(c.campaign) || []).sort((a, b) => b - a);
  const top3 = values.slice(0, 3).reduce((s, x) => s + x, 0);
  return {
    campaign: c.campaign,
    register: c.register,
    contributions: c.contributions,
    // Rounded parts, and a total that is their sum — rounding the total
    // separately left the published table a franc short of adding up.
    total_chf: chf(c.for_chf) + chf(c.against_chf) + chf(c.unsided_chf),
    for_chf: chf(c.for_chf),
    against_chf: chf(c.against_chf),
    unsided_chf: chf(c.unsided_chf),
    imbalance: c.for_chf && c.against_chf ? +(Math.max(c.for_chf, c.against_chf) / Math.min(c.for_chf, c.against_chf)).toFixed(1) : null,
    top3_share: c.chf ? +(top3 / c.chf).toFixed(3) : null,
    largest_disclosed_organisations: [...c.donors.entries()].sort((a, b) => b[1] - a[1]).slice(0, 6)
      .map(([donor, value]) => ({ donor, chf: chf(value) })),
  };
}).sort((a, b) => b.total_chf - a.total_chf);

const sided = campaignList.filter((c) => c.imbalance !== null);
const median = (a) => { const x = [...a].sort((p, q) => p - q); return x.length ? x[x.length >> 1] : null; };

// --- recurring funders (organisations only) --------------------------------
// The same body files under several spellings — "Hauseigentümerverband (HEV)
// Schweiz" and "HEV Schweiz" are one organisation and were two rows in the
// ranking, each with half the money. Merged on the exact-normalised name only:
// a judgement-based merge inside a money table would attribute a contribution
// to a body that did not make it.
const funders = new Map();
for (const r of rows) {
  if (r.donor_type !== 'legal' || !r.donor) continue;
  const raw = r.donor.trim();
  const k = norm(raw);
  if (!k) continue;
  if (!funders.has(k)) funders.set(k, { organisation: raw, spellings: new Set(), place: r.place || null, contributions: 0, chf: 0, campaigns: new Set() });
  const e = funders.get(k);
  e.spellings.add(raw);
  if (raw.length < e.organisation.length) e.organisation = raw;
  e.contributions++; e.chf += r.value_chf;
  if (r.campaign) e.campaigns.add(r.campaign);
}
const funderList = [...funders.values()]
  .map((f) => ({ organisation: f.organisation, spellings: [...f.spellings], place: f.place, contributions: f.contributions, chf: chf(f.chf), campaigns: f.campaigns.size }))
  .sort((a, b) => b.chf - a.chf);

// --- who is behind a campaign committee ------------------------------------
// A referendum committee is a vehicle: anyone may form one, name it what they
// like, and campaign under that name. The register does not say who is behind
// it — but it does say who paid for it, and that is usually the same question.
//
// This is the structure Swiss reporting has repeatedly found behind
// grassroots-sounding names: a committee with a civic title whose disclosed
// funding comes almost entirely from one trade association or one company.
// Publishing it is not an accusation of astroturfing. A single-funded committee
// may be perfectly candid about who backs it; the register simply never puts
// the name and the funder on the same line, and this does.
const COMMITTEE_FLOOR = 100000;         // below this the ratio is noise
const DOMINANT = 0.6;
const committees = new Map();
for (const r of rows) {
  if (r.register !== 'campaign_financing' || !r.actor) continue;
  if (!committees.has(r.actor)) committees.set(r.actor, { committee: r.actor, campaign: r.campaign, position: r.position, chf: 0, contributions: 0, donors: new Map(), natural_chf: 0 });
  const c = committees.get(r.actor);
  c.chf += r.value_chf; c.contributions++;
  if (r.donor_type === 'legal' && r.donor) c.donors.set(r.donor, (c.donors.get(r.donor) || 0) + r.value_chf);
  else c.natural_chf += r.value_chf;
}
const committeeList = [...committees.values()].map((c) => {
  const top = [...c.donors.entries()].sort((a, b) => b[1] - a[1])[0];
  return {
    committee: c.committee,
    campaign: c.campaign,
    position: c.position,
    total_chf: chf(c.chf),
    contributions: c.contributions,
    distinct_organisations: c.donors.size,
    from_individuals_chf: chf(c.natural_chf),
    largest_organisation: top ? top[0] : null,
    largest_organisation_chf: top ? chf(top[1]) : 0,
    largest_share: top && c.chf ? +(top[1] / c.chf).toFixed(3) : null,
    // A committee that IS the organisation — a party or association campaigning
    // under its own name — is not the interesting case; it is only interesting
    // when a separately named vehicle is funded by one body.
    committee_is_its_own_funder: top ? norm(top[0]) === norm(c.committee) : false,
  };
}).sort((a, b) => b.total_chf - a.total_chf);

const singleFunded = committeeList.filter((c) => c.total_chf >= COMMITTEE_FLOOR
  && (c.largest_share ?? 0) >= DOMINANT && !c.committee_is_its_own_funder);

// --- natural persons: counted, never named ---------------------------------
const natural = rows.filter((r) => r.donor_type === 'natural');
const naturalValues = natural.map((r) => r.value_chf).sort((a, b) => b - a);
const naturalDonors = new Set(natural.map((r) => r.donor).filter(Boolean));

const doc = {
  schema: 'evidence-layer/finance-findings@1',
  generated_at: new Date().toISOString(),
  question: 'Who pays for Swiss federal politics, and how few of them are there?',
  legal_basis: src.legal_basis,
  coverage: {
    ...src.coverage,
    campaigns: campaignList.length,
    disclosing_organisations: funderList.length,
    by_register: Object.values(byRegister),
  },
  findings: {
    concentration: {
      median_share_from_the_three_largest_contributions: median(campaignList.map((c) => c.top3_share).filter((x) => x !== null)),
      campaigns_where_three_contributions_are_most_of_the_money: campaignList.filter((c) => (c.top3_share ?? 0) >= 0.5).length,
      of_campaigns: campaignList.length,
      what_it_means: 'A high share means a campaign\'s disclosed funding rests on a handful of contributions. It says nothing about undisclosed money, which is everything below CHF 15,000 and everything spent by a committee under the CHF 50,000 reporting floor.',
    },
    imbalance: {
      campaigns_with_money_on_both_sides: sided.length,
      median_ratio: median(sided.map((c) => c.imbalance)),
      most_lopsided: sided.slice().sort((a, b) => b.imbalance - a.imbalance).slice(0, 10)
        .map((c) => ({ campaign: c.campaign, for_chf: c.for_chf, against_chf: c.against_chf, ratio: c.imbalance })),
      caveat: 'Only campaigns where BOTH sides disclosed can be compared. A side that stayed under the reporting floor, or split itself across committees that each stayed under it, appears as zero — which would read as infinite imbalance and is excluded rather than reported.',
    },
    who_is_behind_the_committee: {
      committees_examined: committeeList.length,
      above_the_floor: committeeList.filter((c) => c.total_chf >= COMMITTEE_FLOOR).length,
      floor_chf: COMMITTEE_FLOOR,
      dominance_threshold: DOMINANT,
      single_funded: singleFunded,
      what_it_is_not: 'Not a claim of astroturfing. A committee funded mainly by one organisation may say so openly, and campaigning through a purpose-formed committee is normal and lawful. The register records the money and the name in separate places; this puts them on one line.',
      what_it_misses: 'Only disclosed money counts. A committee funded below the thresholds, or by many small donors, or by one organisation through several intermediaries, shows nothing here.',
    },
    all_committees: committeeList,
    largest_disclosing_organisations: funderList.slice(0, 40),
    campaigns: campaignList,
    natural_persons: {
      contributions: natural.length,
      distinct_donors: naturalDonors.size,
      total_chf: chf(sum(natural)),
      largest_single_contribution_chf: naturalValues[0] ?? null,
      share_of_all_disclosed_money: rows.length ? +(sum(natural) / sum(rows)).toFixed(3) : null,
      names_withheld: true,
      why: 'The statute publishes these names and the Audit Office republishes them, which is the legislature\'s judgement about disclosure. It is not a licence for this project to assemble a searchable profile of private individuals, so contributions from natural persons are counted here and named nowhere on the site. The raw register extract in finance_disclosures.json is a verbatim copy of the official publication.',
    },
  },
  caveats: [
    'The rules are new and narrow. Disclosure begins at CHF 15,000 for a single donation and at CHF 50,000 of campaign spending; below those floors nothing is reported, so this is not a picture of political money, it is a picture of the part above the thresholds.',
    'Cantonal and municipal politics are not covered by the federal rules at all, and most Swiss politics happens there.',
    'A committee that splits itself into several committees, each spending under the reporting floor, discloses nothing. Whether that happens is not measurable from this register.',
    'Amounts are as filed. The Audit Office checks filings formally; it does not audit whether everything reportable was reported.',
    'Campaign sides are read from the register\'s own position field. Where a filing does not state a side, its money is counted in the campaign total and excluded from the for/against comparison.',
    'Party financing and campaign financing are different obligations with different thresholds and are reported separately; adding them together would compare unlike things.',
    'A large disclosed contribution is an ordinary, lawful, legally required declaration. Nothing here suggests otherwise about any donor.',
    'Donor names are merged only where they normalise to the same string. A body filing under two genuinely different names is still two rows, so the totals for any single organisation are a floor.',
  ],
  sources: { register: src.source, api: `${src.source}/api/frontend/v1/de/campaign_financings` },
};
writeFileSync(`${OUT}/finance_findings.json`, JSON.stringify(doc, null, 1));
console.log(`finance findings: ${campaignList.length} campaigns · ${rows.length} contributions · CHF ${chf(sum(rows)).toLocaleString('de-CH')}`);
console.log(`concentration: median top-3 share ${doc.findings.concentration.median_share_from_the_three_largest_contributions}`);
console.log(`imbalance: ${sided.length} campaigns with money on both sides, median ratio ${doc.findings.imbalance.median_ratio}x`);
console.log(`committees: ${committeeList.length} · ${singleFunded.length} draw >=${(100 * DOMINANT).toFixed(0)}% of disclosed funding from one organisation (floor CHF ${COMMITTEE_FLOOR.toLocaleString('de-CH')})`);
for (const c of singleFunded.slice(0, 12)) console.log(`  ${(100 * c.largest_share).toFixed(0)}%  CHF ${String(c.total_chf).padStart(8)}  ${c.committee.slice(0, 42).padEnd(42)} <- ${String(c.largest_organisation).slice(0, 34)}`);
console.log('largest disclosing organisations:');
for (const f of funderList.slice(0, 12)) console.log(`  CHF ${String(f.chf).padStart(9)} · ${f.campaigns} campaigns · ${f.organisation.slice(0, 52)}`);
