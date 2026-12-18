// Generate datapackage.json (Frictionless Data) for the published dataset —
// the release artifact researchers cite (ADR-0005). Encodes the CC-BY-SA 4.0
// obligations from Lobbywatch's Merkblatt: attribution, ShareAlike, change notice.
import { readFileSync, writeFileSync, statSync, readdirSync, existsSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { layerOf, RETIREMENTS } from './lib/layers.mjs';
import { readJsonIfExists } from './lib/io.mjs';
const OVR = JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8'));
const MODEL_LABELS = Object.keys(OVR.sectors).length, MODEL_BY = OVR._meta?.classified_by ?? 'unknown', MODEL_DATE = OVR._meta?.date ?? 'unknown';

const OUT = 'public/data';
const rows = (f) => readJsonIfExists(`${OUT}/${f}`)?.length ?? null;
const kb = (f) => Math.round(statSync(`${OUT}/${f}`).size / 1024);

const pkg = {
  name: 'swiss-lobbying-voting-evidence',
  title: 'Swiss lobbying & voting — linked evidence dataset',
  description: 'Evidence on how private interests reach public decisions in Switzerland. Covers the '
    + 'PRE-PARLIAMENTARY phase (every federal consultation since 1992, who was invited, who submitted), '
    + 'ACCESS (the Art. 69 building-pass register, including nine years rebuilt from the Internet Archive), '
    + 'the OFFICIAL register of interests, the COMMITTEE STAGE (35,000 preconsultation records back to 1990), '
    + 'what members declare for a living, and rule-making delegated to private '
    + 'standards bodies — plus the complete National Council roll-call archive (4.4M records, terms 47-52). '
    + 'The vote archive is retained as infrastructure, not as the evidence: our own analysis found 97.9% of '
    + 'votes are predicted by party membership alone, so the chamber ratifies decisions taken earlier. The six '
    + 'vote-bloc findings that once shipped here were retired in pre-publication review: every one was null and '
    + 'between them they named 109 people in support of nothing. National Council only — the Council of States '
    + 'publishes named votes (all of them since February 2022) but only in the Amtliches Bulletin, not as a '
    + 'dataset, so its absence here is our limitation rather than Switzerland\'s. '
    + 'Searches that came back EMPTY are published alongside the results. Findings are descriptive '
    + 'associations and leads — never verdicts. See docs/METHODOLOGY.md.',
  // ShareAlike: Lobbywatch's Merkblatt licenses CURRENT data under CC BY-SA 4.0 and applies
  // ShareAlike where Lobbywatch is the main source; we apply it to the whole package to be safe. (Code is licensed separately in the repository.)
  licenses: [{ name: 'CC-BY-SA-4.0', title: 'Creative Commons Attribution-ShareAlike 4.0', path: 'https://creativecommons.org/licenses/by-sa/4.0/' }],
  sources: [
    { title: 'Lobbywatch (interest ties, organizations — current data under CC BY-SA 4.0 per the Lobbywatch Merkblatt of 2019-12-16; historised data is copyright-protected and not used; attribution required)', path: 'https://cms.lobbywatch.ch/sites/lobbywatch.ch/files/exports/lobbywatch_daten_merkblatt.pdf' },
    { title: 'Swiss Parliament open data (members, committees, votes)', path: 'https://www.parlament.ch/en/services/open-data-web-services' },
    { title: 'EFK political finance register', path: 'https://politikfinanzierung.efk.admin.ch' },
    { title: 'Wikidata (person identifiers P1307, P8474)', path: 'https://www.wikidata.org' },
  ],
  contributors: [{ title: 'Swiss lobbying evidence observatory (derived dataset; see change notice)', role: 'author' }],
  // CC-BY-SA change notice:
  notes: 'CHANGES to source data: records are joined across sources via deterministic IDs and Wikidata QIDs; '
    + `bill→sector labels from a keyword classifier; ${MODEL_LABELS} bill titles it cannot place were labelled by a language model (${MODEL_BY}, ${MODEL_DATE}; scripts/data/sector_overrides.json) and are used as recorded, without a person reviewing each label; derived statistics (cohesion, bloc index, permutation `
    + 'p-values) computed by the retired findings producer (withdrawn, not published); is_paid is a proxy for Lobbywatch hauptberuflich. '
    + 'Popolo alignment: politicians ≈ Person (id, name, party→Membership), mandates ≈ Membership '
    + '(person_id, organization, role), organizations ≈ Organization.',
  resources: [
    { path: 'politicians.json', format: 'json', rowCount: rows('politicians.json'), description: 'Current MPs. Popolo Person-like; carries wikidata_qid + lobbywatch_id (the join spine).' },
    { path: 'mandates.json', format: 'json', rowCount: rows('mandates.json'), description: 'Interest ties (Lobbywatch-primary, register fallback). Popolo Membership-like; each row carries source + source_document URL. The classification fields describe the ORGANISATION as Lobbywatch classifies it, not the member: they are no statement about what the member does or intends.',
      schema: { fields: [
        { name: 'politician_id', description: 'Member (join key to politicians.json).' },
        { name: 'organization_name', description: 'Organisation as named by the source.' },
        { name: 'role_title', description: 'Function in the organisation, as stated by the source.' },
        { name: 'industry_sector', description: "Lobbywatch's policy branch of the organisation (register fallback: the register's organisation type)." },
        { name: 'sector_color', description: "Lobbywatch's display colour for that branch." },
        { name: 'interest_group', description: "Lobbywatch's interest group of the organisation." },
        { name: 'target_committee', description: "The committee Lobbywatch assigns to that interest group. It says which committee handles the group's subject, not that the member or the organisation addressed it." },
        { name: 'is_paid', description: 'true where Lobbywatch marks the tie as main occupation (hauptberuflich); null means not stated, not unpaid. For the statutory paid flag use person_interest.json.' },
        { name: 'org_type', description: "Lobbywatch's organisation type." },
      ] } },
    { path: 'organizations.json', format: 'json', rowCount: rows('organizations.json'), description: 'Organizations behind the ties (Lobbywatch). Popolo Organization-like; uid = CHE/UID where known (Zefix join key).',
      schema: { fields: [
        { name: 'political_relevance', description: 'Number of current members with a tie to the organisation in mandates.json. A count, not an assessment.' },
        { name: 'lobbywatch_lobbyeinfluss', description: "Lobbywatch's own rating of the organisation's lobbying influence; third-party, not this project's assessment." },
        { name: 'description, founded_year, revenue_range', description: 'Not filled (always null); kept for schema compatibility.' },
      ] } },
    { path: 'political_parties.json', format: 'json', rowCount: rows('political_parties.json'), description: 'Reference table of federal parties (code, full name, seat counts).' },
    { path: 'sectors.json', format: 'json', rowCount: rows('sectors.json'), description: 'Reference table of the fourteen policy sectors the classifier uses, with organisation and member counts.' },
    { path: 'interest_groups.json', format: 'json', rowCount: rows('interest_groups.json'), description: 'Reference table linking interest domains to the committee that regulates them.' },
    { path: 'vote_records.json', format: 'json', rowCount: rows('vote_records.json'), description: 'A 40-per-member slice of the vote matrix, kept as the fallback input when the full gzipped CSV is unavailable.' },
    { path: '_meta.json', format: 'json', rowCount: 1, description: 'Build metadata for the parlament.ch acquisition: generation time, source, and row counts per table.' },
    { path: '_retrieved.json', format: 'json', rowCount: 1, description: 'Download date of every harvested file the ledger reads, with the evidence for each date; kept current by the monthly refresh (release/st_release/retrieved.py).' },
    { path: 'committees.json', format: 'json', rowCount: rows('committees.json'), description: 'Parliamentary committees.' },
    { path: 'committee_memberships.json', format: 'json', rowCount: rows('committee_memberships.json'), description: 'Committee seats (Popolo Membership-like).' },
    { path: 'parliamentary_votes.json', format: 'json', rowCount: rows('parliamentary_votes.json'), description: 'Per-vote tallies, current term, National Council.' },
    { path: 'vote_records_full.csv.gz', format: 'csv', compression: 'gz', bytes: kb('vote_records_full.csv.gz') * 1024, description: 'FULL per-member vote matrix (current term, complete) — the file findings are reproduced from.' },
    ...[47, 48, 49, 50, 51].map((p) => ({
      path: `vote_records_p${p}.csv.gz`, format: 'csv', compression: 'gz', bytes: kb(`vote_records_p${p}.csv.gz`) * 1024,
      description: `Historical per-member vote matrix, legislative period ${p} — same columns as vote_records_full.csv.gz.`,
    })),
    { path: 'party_finance.json', format: 'json', rowCount: rows('party_finance.json'), description: 'EFK party income disclosures.' },
    { path: 'parliamentary_votes_all.csv.gz', format: 'csv', compression: 'gz', bytes: kb('parliamentary_votes_all.csv.gz') * 1024, description: 'Vote metadata for ALL loaded terms (titles, dates, tallies) — drives sector classification of historical bills.' },
    { path: 'person_party_history.json', format: 'json', rowCount: rows('person_party_history.json'), description: 'Faction membership stints per person (parlament.ch MemberParlGroupHistory) — era-correct party labels for historical analyses.' },
    { path: 'longitudinal.json', format: 'json', rowCount: 1, description: 'Longitudinal analyses over six terms: faction cohesion (Rice), election-year effects, sector split scores, the distribution of participation (no individual members), coalition geometry. Reproducible from this data package; deterministic.' },
    { path: 'person_committee_history.json', format: 'json', rowCount: rows('person_committee_history.json'), description: 'Committee membership stints per person since 1995 (parlament.ch MemberCommitteeHistory).' },
    // --- influence pathways (the work that replaced vote-based detection) ---
    { path: 'consultations.json', format: 'json', rowCount: rows('consultations.json'), description: 'Every federal consultation since 1992 harvested from Fedlex: dates, responsible institution, status, and links to the legal acts it fed into.' },
    { path: 'consultation_documents.json', format: 'json', rowCount: 1, description: 'Index of 36,000+ documents attached to consultations, classified by kind (Ergebnisbericht, addressee list, draft, synoptic table), each with its file URL.' },
    { path: 'consultation_structure.json', format: 'json', rowCount: 1, description: 'Structural x-ray of the consultation phase: window lengths against the VlG Art. 7 minimum, era trend, holiday-adjusted effective time, and the ordinance-versus-statute comparison.' },
    { path: 'participation.json', format: 'json', rowCount: 1, description: 'Who the state invites into consultations, by the statutory categories of VlG Art. 4 Abs. 3, extracted from addressee lists.' },
    { path: 'respondents.json', format: 'json', rowCount: 1, description: 'Who actually submits positions, extracted from the Verzeichnis der Eingaben in Ergebnisberichte.' },
    { path: 'consultation_outcomes.json', format: 'json', rowCount: 1, description: 'Which settled consultations can be traced to a resulting legal act, stratified by era because Fedlex linkage completeness rises steeply over the period.' },
    { path: 'engagement.json', format: 'json', rowCount: 1, description: 'Whose submission the administration actually argues with: mentions of each respondent in the body of the result report, outside the list of submissions.' },
    { path: 'participation_gap.json', format: 'json', rowCount: 1, description: 'Invited versus heard, matched per organisation across consultations publishing both lists.' },
    { path: 'person_interest.json', format: 'json', rowCount: rows('person_interest.json'), description: 'The OFFICIAL parliamentary register of interests (PersonInterest), with the statutory Paid flag and per-row modification dates.' },
    { path: 'badges.json', format: 'json', rowCount: 1, description: 'Current Art. 69 ParlG building-access register: which member sponsored a pass, of which type, and for which organisation. No pass holder is named (one register only; ADR-0008).' },
    { path: 'badge_history.json', format: 'json', rowCount: 1, description: 'Nine years of the building-access register reconstructed from Internet Archive captures, with the duration of each sponsor-to-organisation relationship.' },
    { path: 'access_findings.json', format: 'json', rowCount: 1, description: 'Current building-access sponsorships where the sponsoring member also declares a paid tie to that same body.' },
    { path: 'rapporteur_findings.json', format: 'json', rowCount: 1, description: 'Rapporteur assignments where the member presenting a business to the chamber holds a declared paid mandate in that business\'s policy domain.' },
    { path: 'private_standards.json', format: 'json', rowCount: 1, description: 'Consolidated federal acts that make a privately written standard binding by reference — delegated rule-making that appears in no register of influence.' },
    { path: 'preconsultations.json', format: 'json', rowCount: rows('preconsultations.json'), description: 'Every recorded committee preconsultation sitting since 1990 — which committee took which item of business, on which day. The only public index to the closed committee stage.' },
    { path: 'committee_pipeline.json', format: 'json', rowCount: 1, description: 'The committee stage read against composition: scale, time business spends there, and how dense the receiving committee is in paid ties to the subject it is handling.' },
    { path: 'occupations.json', format: 'json', rowCount: rows('occupations.json'), description: 'The parliamentary occupation register (PersonOccupation): declared job, employer and job title — the employer field that the register of interests does not carry.' },
    { path: 'occupation_findings.json', format: 'json', rowCount: 1, description: 'Main employment against committee remit, and how much of it is findable in the register of interests that readers actually consult.' },
    { path: 'parl_groups.json', format: 'json', rowCount: 1, description: 'The Art. 63 ParlG register of parliamentary groups, parsed from the monthly PDF: every group, its chairs, its members, and the organisation providing its secretariat.' },
    { path: 'group_findings.json', format: 'json', rowCount: 1, description: 'Parliamentary groups read against the pass register and the register of interests: who provides several secretariats, which hosts also hold building access, and where a group chair holds a paid mandate from the body running it.' },
    { path: 'finance_disclosures.json', format: 'json', rowCount: 1, description: 'Every disclosure filed under Art. 76b ff. BPR since 2023, harvested from 1,405 separate spreadsheets and put in one table: party income, campaign donations, donor, amount and date. Private individuals carry a stable pseudonym (ADR-0008); organisations are named.' },
    { path: 'finance_findings.json', format: 'json', rowCount: 1, description: 'What the finance register says once it is added up: how concentrated campaign funding is, how lopsided the two sides of a referendum are, and which organisations recur.' },
    { path: 'model_text.json', format: 'json', rowCount: 1, description: 'NEGATIVE: consultation submissions matched against the text an amendment added, with the earlier consolidation subtracted so quoted statute cannot score. Wording unique to one submission does not verbatim survive into Swiss federal law on this sample.' },
    { path: 'pre_draft.json', format: 'json', rowCount: 1, description: 'The register that does not exist, partly rebuilt: passages in which a Federal Council message discloses that outside actors helped prepare the draft.' },
    { path: 'historic_consultations.json', format: 'json', rowCount: 1, description: 'Federal consultations 1960-1991 from the Federal Archives metadata database — titles, lead department, dates and Federal Gazette references.' },
    { path: 'longrun_consultations.json', format: 'json', rowCount: 1, description: 'Sixty-six years of consultation windows, 1960-2026, with the two sources kept apart and the boundary marked.' },
    { path: 'cantonal_interests.json', format: 'json', rowCount: 1, description: 'The registers of members\' interest ties published as open data by Basel-Stadt, Basel-Landschaft and Bern — the only three cantons that publish one a machine can read.' },
    { path: 'cantonal_findings.json', format: 'json', rowCount: 1, description: 'The cantonal registers read against the federal one: organisations holding ties at more than one level of the Swiss state, where no single register can see them.' },
    { path: 'precedent.json', format: 'json', rowCount: 1, description: 'Prior journalism as a benchmark: documented lobbying cases with citations, whether each capability here surfaces them, the named blind spots, and the watchlist of organisations carried over from past reporting.' },
    { path: 'former_members.json', format: 'json', rowCount: JSON.parse(readFileSync(`${OUT}/former_members.json`, 'utf8')).members.length, description: 'Official name, council, canton, faction and membership period for every PersonNumber in the faction history, committee history or Wikidata spine (parlament.ch MemberCouncilHistory, German rows).' },
    { path: 'simap_awards.json.gz', format: 'json', compression: 'gz', bytes: kb('simap_awards.json.gz') * 1024, rowCount: JSON.parse(gunzipSync(readFileSync(`${OUT}/simap_awards.json.gz`))).awards.length, description: 'Award and direct-award notices of cantons, municipalities and carriers of cantonal or communal tasks from the public simap.ch API (since the 2024-07-01 relaunch): authority, canton, procedure, CPV, value, supplier organisation, stated legal ground. Supplier names are kept only for legal persons. Not an official publication; the notices on www.simap.ch are authoritative.' },
    { path: 'simap_awards_archive.json.gz', format: 'json', compression: 'gz', bytes: kb('simap_awards_archive.json.gz') * 1024, rowCount: JSON.parse(gunzipSync(readFileSync(`${OUT}/simap_awards_archive.json.gz`))).awards.length, description: 'Award notices of cantons, municipalities and carriers of cantonal or communal tasks from archive.simap.ch, 2021-01-01 to 2024-06-30 (before the platform relaunch): authority, canton, level, procedure, CPV, publication date; value, supplier organisation and stated legal ground for a fixed 1-in-10 sample only. Supplier names are kept only for legal persons. Not an official publication; the notices on www.simap.ch are authoritative.' },
    { path: 'subsidies.json', format: 'json', rowCount: 1, description: 'Federal spending aggregates from the Federal Finance Administration (by type and by task area). No recipient-level data: none is published for federal subsidies.' },
    { path: 'procurement.json', format: 'json', rowCount: 1, description: 'Every central federal administration contract above CHF 50,000 for 2021-2023, harvested from the annual spreadsheets: department, unit, supplier, object, procedure, dates and value.' },
    { path: 'procurement_findings.json', format: 'json', rowCount: 1, description: 'Federal procurement joined to the influence registers: which suppliers to the administration also hold a paid mandate, a building pass, a parliamentary group secretariat, an advisory board or a campaign-funding record.' },
    { path: 'refutations.json', format: 'json', rowCount: 1, description: 'The base rates this project computed while retiring its own headlines, each published beside the claim it killed and the exact inferential step it breaks. A base rate without its claim is a statistic, and a free-floating statistic is available to the accused as exoneration.' },
    { path: 'leads.json', format: 'json', rowCount: 1, description: 'SYSTEM TWO. Every published lead, from three generators validated three different ways — precedent recall, occupancy calibration, and change diffs. Each lead names which of the standards conditions it speaks to and whose condition that is, its evidence rows, what it cost to retrieve, and what would explain it innocently.' },
    { path: 'lead_register.json', format: 'json', rowCount: 1, description: 'Every organisation in every register the project holds, scored by how many distinct stages of the influence process it occupies at once. The documented journalism cases are used as calibration rather than output: they rank near the top, and the reporting threshold is taken from the weakest of them. What scores alongside them and has no case written about it is a lead.' },
    { path: 'slate_attribution.json', format: 'json', rowCount: 1, description: 'A refutation: whether the Art. 63 register of parliamentary groups can explain who files near-identical text together, or identify who convened them. It cannot, in either direction — the register is too dense to discriminate, and outside-run secretariats are the base rate rather than the exception. Published so the claim this project nearly made stays refuted.' },
    { path: 'text_reuse.json', format: 'json', rowCount: 1, description: 'Near-identical wording across parliamentary interventions: every pair above a containment threshold, classified by whether an ordinary explanation applies, plus the coordinated cross-party slates that remain.' },
    { path: 'advisory_bodies.json', format: 'json', rowCount: 1, description: 'Standing advisory bodies — politischer Beirat, Groupe de réflexion, Informationsgruppe — with sitting parliamentarians on them, extracted from the free text of the register of interests where they have no category of their own.' },
    { path: 'interlocks.json', format: 'json', rowCount: 1, description: 'The interest network projected onto organisations: two bodies linked when the same parliamentarian declares both, computed twice (all declarations, and paid mandates only) with components and bridge organisations.' },
    { path: 'access_map.json', format: 'json', rowCount: 1, description: 'How many of the five formal entitlements — paid mandate, building pass, group secretariat, standing consultation invitation, being argued with in a result report — each organisation holds at once. The join no Swiss register performs.' },
    { path: 'watch_digest.json', format: 'json', rowCount: 1, description: 'Changes across the public influence registers since the previous run.' },
    { path: 'register_changes.json', format: 'json', rowCount: 1, description: 'Interest declarations added or removed, and paid-status changes, between two snapshots of the interest register (local lead; never published).' },
    // --- searches that came back empty, published with the results ---
    { path: 'disclosure_findings.json', format: 'json', rowCount: 1, description: 'NEGATIVE: the Art. 11 ParlG speech-disclosure test. Cannot establish the "directly affects" standard from available data; the named list is deliberately empty and the reason is recorded in the file.' },
    { path: 'doc_provenance.json', format: 'json', rowCount: 1, description: 'NEGATIVE: PDF authorship metadata over consultation documents found no external drafting provenance. Personal names are counted and never published.' },
    { path: 'business_outcomes.json', format: 'json', rowCount: 1, description: 'NEGATIVE: how parliamentary business ends cannot be profiled from BusinessStatus, which is effectively constant. The instrument-type census is retained as reference data.' },
    { path: 'capture_history.json', format: 'json', rowCount: 1, description: 'Committee-capture series across six terms: hypergeometric enrichment of currently-tied MPs on sector-relevant National Council committees, term by term. Recruitment-pipeline lens; anachronism caveats inside.' },
  ],
};

// Every resource carries the layer it belongs to, and whether a reader can
// actually reproduce it from what is published. Some leads are derived from
// harvested caches that are too large to publish — that is a real limit on
// ADR-0003, and it is recorded per file rather than left for someone to
// discover. A lead nobody can recompute is still a lead, but it is a weaker one.
const scriptSrc = Object.fromEntries(readdirSync('scripts')
  .filter((f) => f.startsWith('build_') && f.endsWith('.mjs'))
  .map((f) => [f, readFileSync('scripts/' + f, 'utf8')]));
const producerOf = (file) => Object.keys(scriptSrc).find((f) => new RegExp('writeFileSync[\\s\\S]{0,160}' + file.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).test(scriptSrc[f])) || null;
for (const r of pkg.resources) {
  r.layer = layerOf(r.path) || 'unclassified';
  const prod = producerOf(r.path);
  r.produced_by = prod ? 'scripts/' + prod : null;
  r.reproducible_from_published_data = prod ? !/['"`]db\//.test(scriptSrc[prod]) : true;
}
// Retired resources leave the published set but keep their provenance. The
// package says what was withdrawn and why, so a reader can tell a retraction
// from an omission.
pkg.retired = Object.entries(RETIREMENTS).map(([path, why]) => ({ path, why, withdrawn: path === 'text_reuse.json' ? '2026-12-03' : path === 'access_history_findings.json' ? '2026-12-02' : '2026-09-11' }));
pkg.resources = pkg.resources.filter((r) => layerOf(r.path) !== 'retired');
// Leads stay on the machine that produced them: they are not tracked in git and
// never ship (rules: layers / tracked_leads). The package names them so a reader
// knows they exist, but does not list them as resources.
pkg.local_only_leads = pkg.resources.filter((r) => r.layer === 'lead').map((r) => r.path);
pkg.resources = pkg.resources.filter((r) => r.layer !== 'lead');
pkg.layers = {
  retired: 'Withdrawn from publication and kept on disk with the reason. Never deleted — a deletion makes a retraction permanent, and this project has reversed itself repeatedly.',
  record: 'System one, the transparency layer: published facts with provenance. Assembles, joins and timestamps; selects nothing and concludes nothing.',
  lead: 'System two, the watchdog: reads only record files, matches against documented technique, ranks by corroboration across registers, and compares over time. Every output is a question with named evidence, never a verdict.',
  counts: pkg.resources.reduce((a, r) => ({ ...a, [r.layer]: (a[r.layer] || 0) + 1 }), {}),
  not_reproducible_from_published_data: pkg.resources.filter((r) => !r.reproducible_from_published_data).map((r) => r.path),
};

writeFileSync(`${OUT}/datapackage.json`, JSON.stringify(pkg, null, 2) + '\n');
console.log(`Wrote ${OUT}/datapackage.json (${pkg.resources.length} resources, license CC-BY-SA-4.0)`);
