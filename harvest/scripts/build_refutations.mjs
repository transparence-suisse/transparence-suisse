// The base rates, welded to the claims they kill.
//
// This project retired eight headlines. The numbers that killed them are the
// only outputs that survived audit unchanged, and a reviewer argued they are
// the real product. Half of that is right, and the half that is wrong matters:
// these are DERIVED from the archive, and the archive — nine years of a
// building-pass register reconstructed from the Internet Archive because the
// state overwrites its own PDF — is irreplaceable in a way a recomputable
// number is not. Irreplaceable beats reproducible. The archive is the product.
//
// Two rules this file exists to enforce:
//
// 1. A BASE RATE WITHOUT THE CLAIM IT KILLS IS NOT A REFUTATION. It is a
//    statistic, and a free-floating statistic is available to the accused as
//    blanket exoneration. Every entry below names the claim, verbatim, and the
//    exact inferential step the number breaks. This project is its own source:
//    every claim here is one it published and withdrew, which makes the list
//    self-authenticating and immune to the charge of refuting straw men.
//
// 2. THEY ARE WELDED TO THE GAPS. Published alone, "84.2% is normal" reads as
//    an acquittal, and its most enthusiastic readers would be the organisations
//    providing the secretariats. Bolted to the three facts no Swiss register
//    records, the same numbers read as an indictment of the registers.
import { readFileSync, writeFileSync } from 'node:fs';

const OUT = 'public/data';
const read = (f) => JSON.parse(readFileSync(`${OUT}/${f}`, 'utf8'));
const ledger = JSON.parse(readFileSync('scripts/data/retractions.json', 'utf8'));
const claimOf = (id) => ledger.retractions.find((r) => r.id === id);

const slate = read('slate_attribution.json');
const groups = read('parl_groups.json').groups;

// The provider distribution. Publishing 84.2% bare is weaker than it looks: if
// the providers were mostly universities or one-person consultancies the number
// would mean something quite different from industry associations.
const PERSONAL = /(gmail|outlook|hotmail|bluewin|gmx|yahoo|protonmail)\./i;
const kind = (g) => {
  const s = g.secretariat || {};
  if (!s.host_organisation) return s.email_domain ? (PERSONAL.test(s.email_domain) ? 'personal address' : 'domain, no named body') : 'none recorded';
  if (/\.admin\.ch$/i.test(s.email_domain || '')) return 'federal administration';
  const h = s.host_organisation;
  if (/hochschule|universit|fachhochschule|institut/i.test(h)) return 'university or institute';
  if (/verband|verein|association|föderation|federation|union|chambre|kammer/i.test(h)) return 'association or federation';
  if (/\b(ag|gmbh|sàrl|sa)\b/i.test(h)) return 'company or agency';
  return 'other outside organisation';
};
const providers = {};
for (const g of groups) providers[kind(g)] = (providers[kind(g)] || 0) + 1;

const refutations = [
  {
    id: 'external-secretariats',
    base_rate: slate.share_provided_by_an_outside_organisation,
    stated: `${(100 * slate.share_provided_by_an_outside_organisation).toFixed(1)}% of all ${groups.length} registered parliamentary groups have their secretariat provided by an outside organisation.`,
    kills: claimOf('slate-secretariats'),
    the_inference_it_breaks: 'From "organisation X provides this group\'s secretariat" to "this group is captured". The step fails because outside provision is the ordinary condition of an Art. 63 group, not an exception: the militia parliament gives groups no budget and no staff, so someone outside does the work.',
    provider_distribution: providers,
    why_the_distribution_matters: 'The headline rate is weaker than it looks without this. Outside provision by an industry federation and by a university mean different things, and a reader cannot tell which they are looking at from the rate alone.',
    half_life: 'Longest of the four. It is anchored to an institutional constant — the parliament provides groups with no staff — so it moves only if the parliamentary law or the services reform changes. A change in DISCLOSURE rules would move the measured rate without moving the reality, and would break any time series across that boundary.',
  },
  {
    id: 'group-overlap',
    base_rate: slate.register_density.probability_two_random_members_share_a_group,
    stated: `Two members of parliament drawn at random share at least one parliamentary group ${(100 * slate.register_density.probability_two_random_members_share_a_group).toFixed(0)}% of the time — ${slate.register_density.groups} groups over ${slate.register_density.members_in_at_least_one_group} members, median ${slate.register_density.median_groups_per_member} groups each.`,
    kills: { claimed: 'Members who filed near-identical text can be linked through a parliamentary group they share', why_false: 'At this density shared membership is the ordinary condition of the chamber. A permutation null of random slates reaches the same attribution rate with p = ' + slate.attribution.permutation_p_for_the_attribution_rate + '.', retracted: '2026-09-10' },
    the_inference_it_breaks: 'From "these members share a group" to "this group explains their coordination". It also breaks the mirror inference: a shared group cannot EXONERATE a pattern either, because the match would have occurred anyway.',
    caveat: 'This refutes the careless version. An investigator who says "both sit in the pharmaceutical group" is making a much narrower claim with a much lower marginal. The useful artefact is the per-group marginal, not this scalar.',
    half_life: 'Drifts upward as the number of registered groups grows, so the refutation strengthens with time. Recompute per legislature.',
  },
];

const doc = {
  schema: 'watchdog-layer/refutations@1',
  generated_at: new Date().toISOString(),
  the_thesis: 'Swiss influence is not anomalous and concealed. It is structural, ubiquitous and largely declared — which is why anomaly-detection methods find nothing, and why finding nothing is the correct result rather than a failure of effort.',
  why_that_is_a_positive_claim: 'It is falsifiable and it is about how the system works, not about what this project failed to do. "84.2% of groups are outside-run" is not only "you cannot detect capture from secretariat provision"; it is "outside organisations supply the working infrastructure of parliamentary groups as the norm, because the militia parliament supplies none."',
  what_this_project_is_not_claiming: 'That there is nothing to find. These numbers say a method fails, not that influence is absent — and this project failed at its stated goal of detecting it. Eight headlines were retired. That is the honest order: we were wrong eight times, and this is the reusable part.',
  these_are_only_safe_beside_the_gaps: 'Published alone, base rates function as exoneration, and their most enthusiastic readers would be the bodies they describe. They belong next to the three facts no Swiss federal register records — see leads.json. Together they read as an indictment of the registers rather than an acquittal of their subjects.',
  the_product_is_the_archive: 'These numbers are derived from the assembled registers and are recomputable by anyone who holds them. The nine years of building-pass history reconstructed from the Internet Archive — because the federal register overwrites its own PDF — are not recomputable by anyone. Irreplaceable beats reproducible.',
  rule: 'A base rate published without the claim it kills is a statistic, not a refutation. Every entry names the claim verbatim and the inferential step it breaks. Every claim here is one this project itself published and withdrew.',
  refutations,
  source_ledger: 'scripts/data/retractions.json',
};
writeFileSync(`${OUT}/refutations.json`, JSON.stringify(doc, null, 1));
console.log(`refutations: ${refutations.length} base rates, each welded to the claim it killed`);
for (const r of refutations) console.log(`  ${r.stated.slice(0, 88)}`);
console.log(`provider distribution: ${Object.entries(providers).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${k} ${n}`).join(' · ')}`);
