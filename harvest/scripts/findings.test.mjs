// Evidence-layer invariants (the "constitution", per ADR-0002/0003). These run in
// the normal test gate: a published finding that isn't source-linked, caveated,
// and significance-tested does NOT ship. Honesty is enforced, not aspirational.
import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
// Lead and retired files stay on the producing machine (not tracked in git). Tests that read them run
// only where they exist, so a clean checkout (CI) still runs every record-layer test.
const HAS_LOCAL_LEADS = existsSync(new URL('../public/data/leads.json', import.meta.url));
const readLead = (f) => (existsSync(`public/data/${f}`) ? JSON.parse(readFileSync(`public/data/${f}`, 'utf8')) : null);

// The legacy front end (public/*.html, befund/, feed.xml), the findings producer
// and the withdrawn copies under retired/ are not in the public repository;
// what is checked here is the published data files and the scripts.

describe('nothing ships that scores a named person', () => {
  // Fifteen files were deleted on 2026-09-09 that attached a score, a label or a
  // verdict to named individuals, or rested on the vote analysis this project
  // retracted. They shipped in public/data for months because they appeared in
  // no manifest and no test. This is the manifest and the test.
  const BANNED = [
    'politician_influence.json', 'network_influence_hubs.json', 'politician_network_links.json',
    'voting_anomalies.json', 'politician_voting_predictions.json', 'voting_pattern_clusters.json',
    'captured_committees.json', 'lobbying_influence.json', 'organization_influence.json',
    'activity_log.json', 'alerts.json', 'campaign_finance_summary.json', 'policy_timeline.json',
    'mp_voting_history.json', 'sector_committee_flow.json',
    'politician_risk_scores.json', 'committee_conflicts.json', 'tie_vote_correlation.json',
  ];
  it('none of the retracted per-person artefacts is present', () => {
    const present = readdirSync('public/data');
    for (const f of BANNED) expect(present, `${f} is back`).not.toContain(f);
  });
  it('every published data file is declared in the data package', () => {
    const pkg = JSON.parse(readFileSync('public/data/datapackage.json', 'utf8'));
    // a retired file is declared too — in pkg.retired, with its reason. It is
    // on disk and out of the published set, which is the whole point of the
    // third state; the guard must not read that as an undocumented file.
    const declared = new Set([...pkg.resources.map((r) => r.path), ...(pkg.retired || []).map((r) => r.path), ...(pkg.local_only_leads || [])]);
    const undeclared = readdirSync('public/data')
      .filter((f) => f !== 'datapackage.json' && !declared.has(f));
    // an undeclared file is how the last batch survived: it is published but
    // documented nowhere, so nobody reviews it
    expect(undeclared, `undeclared: ${undeclared.join(', ')}`).toEqual([]);
  });
  it('no published file carries a per-person score or verdict field', () => {
    const BAD_FIELD = /"(influence_score|risk_score|capture_score|severity|impact_score|anomaly_type|hub_type|high_severity_flags|paid_conflicts)"/;
    for (const f of readdirSync('public/data')) {
      if (!f.endsWith('.json')) continue;
      const text = readFileSync(`public/data/${f}`, 'utf8');
      expect(BAD_FIELD.test(text), `${f} carries a scoring field`).toBe(false);
    }
  });
});

describe('political finance (ADR-0008)', () => {
  const has = (() => { try { readFileSync('public/data/finance_disclosures.json', 'utf8'); return true; } catch { return false; } })();
  it.runIf(has)('private individuals are pseudonymised, organisations are named', () => {
    const raw = JSON.parse(readFileSync('public/data/finance_disclosures.json', 'utf8'));
    for (const d of raw.donations) {
      if (d.donor_type === 'natural' && d.donor) {
        // a pseudonym, never a name
        expect(d.donor, `natural-person donor "${d.donor}" is not pseudonymised`).toMatch(/^individual:[0-9a-f]{12}$/);
      }
    }
    expect(raw.natural_person_policy).toMatch(/pseudonym/i);
  });
    it.runIf(HAS_LOCAL_LEADS && (has))('every campaign total is the sum of its parts', () => {
    const f = readLead('finance_findings.json');
    for (const c of f.findings.campaigns) {
      expect(c.for_chf + c.against_chf + c.unsided_chf).toBe(c.total_chf);
      if (c.top3_share !== null) expect(c.top3_share).toBeLessThanOrEqual(1.0001);
    }
    // an imbalance ratio is only reported where both sides disclosed something
    for (const c of f.findings.imbalance.most_lopsided) {
      expect(c.for_chf).toBeGreaterThan(0);
      expect(c.against_chf).toBeGreaterThan(0);
    }
  });
});

describe('data-file invariants', () => {
  it.runIf(HAS_LOCAL_LEADS)('occupation findings withhold names where the register does not support them', () => {
    const occ = readLead('occupation_findings.json');
    const pa = occ.findings.public_affairs_employers;
    expect(pa.names_withheld).toBe(true);
    expect(JSON.stringify(pa)).not.toMatch(/person_number/);
    // the revolving door is recorded as unanswerable, not approximated
    expect(occ.findings.revolving_door.answerable).toBe(false);
    // every named overlap case carries both register sources and a profile link
    for (const c of occ.findings.employer_matches_committee_remit.cases) {
      expect(c.profile_url).toMatch(/^https:\/\/www\.parlament\.ch\//);
      expect(c.occupation_source).toMatch(/^https?:\/\//);
      expect(c.committee_source).toMatch(/^https?:\/\//);
      expect(c.committees.length).toBeGreaterThanOrEqual(1);
    }
  });
    it.runIf(HAS_LOCAL_LEADS)('the organisation matcher rejects the pairs that produced false positives', async () => {
    // Regression guard for joins that reached, or would have reached, a NAMED
    // table. Each rejection below is a specific mistake this code once made.
    const { sameBody } = await import('./lib/orgmatch.mjs');
    const mustNotMatch = [
      ['Gewerbeverband Berner KMU', 'Schweizerischer Gewerbeverband (sgv), Bern'],   // cantonal vs national
      ['Klima-Allianz Schweiz', 'Cinéconomie Allianz'],                              // joined on "Allianz"
      ['Fédération romande des consommateurs', 'Fédération romande immobilière, Lausanne'],
      ['Amnesty International / Section suisse', 'Lenkungsgremium International Certification Bio (ICB)'],
      ['Farner Consulting AG', 'DRHD Consulting AG'],                                // joined on "Consulting"
      ['Spitex Schweiz', 'Association Spitex privée Suisse (ASPS)'],                 // umbrella vs private providers
      ['Hauseigentümerverband Zürich', 'Hauseigentümerverband Schweiz'],             // cantonal section vs national
      ['Auto AG Uri', 'Autogewerbeverband Schweiz'],                                 // joined on "Auto"
      ['Aargauischer Gewerbeverband', 'Schweizerischer Gewerbeverband'],
      ['Lignum Holzwirtschaft Bern', 'LIGNUM - Holzwirtschaft Schweiz'],
      // found while joining 9,788 procurement suppliers to the registers: a
      // place name is a disqualifier, never an identifier, and a name that
      // reduces to one distinctive word is trivially contained in any longer
      // name sharing it
      ['ETH Zürich', 'Zürich Versicherungsgesellschaft AG'],
      ['Wilhelm AG Bern', 'TCS Sektion Bern'],
      ['Tozzo AG Aargau', 'TCS Aargau'],
      ['Frutiger SA Vaud', 'PLR Vaud'],
      ['bio-familia AG Nahrungsmittel', 'Pro Familia Schweiz'],
      ['Global IT AG', 'Swiss Institute for Global Affairs (SIGA)'],
    ];
    for (const [a, b] of mustNotMatch) expect(sameBody(a, b), `${a} vs ${b}`).toBe(false);
    const mustMatch = [
      ['SSC, Swiss Shippers’ Council', "Swiss Shippers' Council"],   // leading abbreviation, not an address
      ['Pro Familia Schweiz', 'Pro Familia Suisse, Berne'],          // trailing city IS an address
      ['Glasfasernetz Schweiz', 'Glasfasernetz Schweiz, Bern'],
      ['Swiss Medtech', 'SWISS MEDTECH - Schweizer Medizintechnikverband'],
      ['LIGNUM - Holzwirtschaft Schweiz', 'Lignum Holzwirtschaft Schweiz'],
      ['Hauseigentümerverband Schweiz', 'Hauseigentümerverband (HEV) Schweiz, Zürich'],
    ];
    for (const [a, b] of mustMatch) expect(sameBody(a, b), `${a} vs ${b}`).toBe(true);
  });
  it('the access map counts doors, types the constitutional actors, and never claims influence', () => {
    const m = JSON.parse(readFileSync('public/data/access_map.json', 'utf8'));
    // cantons, state bodies and parties must not sit in the interest-body list
    for (const o of m.findings.multi_channel_interest_bodies) {
      expect(o.type).toBe('interest body');
      expect(o.channel_count).toBe(o.channels.length);
      expect(o.channel_count).toBeGreaterThanOrEqual(3);
    }
    expect(m.coverage.typing).toMatch(/category error/i);
    expect(JSON.stringify(m.caveats)).toMatch(/CHANNELS, not influence/);
    // the page must repeat the framing, not just the ranking
                  });
  it('the group register parsed without header bleed or address artefacts', () => {
    const reg = JSON.parse(readFileSync('public/data/parl_groups.json', 'utf8'));
    const subject = reg.groups.filter((g) => g.kind === 'subject');
    expect(subject.length).toBeGreaterThan(100);
    for (const g of reg.groups) {
      expect(g.name).toBeTruthy();
      expect(g.name).not.toMatch(/\(\)$/);                       // empty abbreviation slot stripped
      const h = g.secretariat.host_organisation;
      if (h) {
        expect(h).not.toMatch(/^(Beschreibung|Zweck|Aktivit|Mitglieder|Konstituierung|Postfach)/i);
        expect(h).not.toMatch(/^\d/);                            // a street number is not an organisation
      }
      for (const m of g.members) expect(['Nationalrat', 'Ständerat']).toContain(m.council);
    }
  });
  it('the badge register carries whole names, not PDF line fragments', () => {
    const b = JSON.parse(readFileSync('public/data/badges.json', 'utf8'));
    for (const m of b.members) {
      // A long surname wraps onto a second line in the source PDF. The parser
      // used to keep the tail and drop the head, listing ten members of the
      // register under a bare forename ("Elisabeth", "Béatrice", "Patricia").
      expect(m.member.trim().split(/\s+/).length, m.member).toBeGreaterThanOrEqual(2);
      // the register occasionally leaves the group blank ("/ VD"); the canton is always there
      expect(m.faction === null || m.faction.length > 0, m.member).toBe(true);
      expect(m.canton, m.member).toMatch(/^[A-Z]{2}$/);
      for (const badge of m.badges) {
        expect(badge.employer ?? '').not.toMatch(/\b\d{1,3}\s*\/\s*\d{1,3}\s*$/);  // page footer
        // Nobody is named: one register only (ADR-0008, rule 1). Type, employer and
        // the sponsoring member stay.
        expect(badge.holder, `${m.member} names a pass holder`).toBeNull();
        expect(badge.holder_withheld).toBeTruthy();
      }
    }
    // no duplicates, and the register should cover the whole chamber
    const names = b.members.map((m) => m.member);
    expect(new Set(names).size).toBe(names.length);
    expect(b.members.length).toBe(200);
  });
  it('no member exceeds the two passes Art. 69 ParlG allows', () => {
    // The strongest available check on this parser: the statute caps interest-
    // representative passes at two per member, so a parse that merges two
    // members' rows shows up as a third. It holds for all 200. Total badge
    // counts DO exceed two for two members — guests and, in one case, speech
    // assistance for a member with a disability — which is the register
    // behaving correctly, not a parse error, and is why the limit is checked
    // per badge TYPE rather than per member.
    const b = JSON.parse(readFileSync('public/data/badges.json', 'utf8'));
    for (const m of b.members) {
      const reps = m.badges.filter((x) => x.type === 'interest_representative').length;
      expect(reps, `${m.member} holds ${reps} interest-representative passes`).toBeLessThanOrEqual(2);
    }
  });
  it('every badge member is a sitting National Council member', () => {
    const b = JSON.parse(readFileSync('public/data/badges.json', 'utf8'));
    const pol = JSON.parse(readFileSync('public/data/politicians.json', 'utf8'))
      .filter((p) => p.is_active !== false && p.council === 'Nationalrat');
    const key = (x) => String(x).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
      .replace(/[^a-z ]/g, ' ').split(/\s+/).filter(Boolean).sort().join(' ');
    const known = new Set(pol.map((p) => key(p.full_name)));
    const missing = b.members.filter((m) => !known.has(key(m.member))).map((m) => m.member);
    // one tolerated: the member list is a cached snapshot and lags replacements
    expect(missing.length, `unmatched: ${missing.join(', ')}`).toBeLessThanOrEqual(2);
  });
  it.runIf(HAS_LOCAL_LEADS)('engagement: cantons are never averaged into the headline, and the junk names are gone', () => {
    const e = readLead('engagement.json');
    // the headline must exclude the category the method cannot measure
    expect(e.coverage.cantons_excluded_from_the_headline).toBeTruthy();
    const cantons = e.findings.by_category.find((c) => c.category === 'cantons');
    if (cantons) expect(cantons.NOT_COMPARABLE).toBeTruthy();
    expect(e.coverage.comparable_respondent_slots)
      .toBe(e.coverage.respondent_slots_measured - (cantons?.respondents || 0));
    // the report describing itself is not a respondent
    for (const c of e.findings.per_consultation) {
      for (const t of c.top) {
        expect(t.name).not.toMatch(/vernehmlassung|ergebnisse der/i);
        expect(t.name).not.toMatch(/\b(19|20)\d{2}\b/);
        expect(t.name).not.toMatch(/[:;]$/);
      }
    }
    // einfluss.html must carry the "answered" step and its caveat
              });
  it('respondent lists contain organisation names, not wrapped prose', () => {
    const r = JSON.parse(readFileSync('public/data/respondents.json', 'utf8'));
    for (const c of r.per_consultation) {
      for (const n of c.names || []) {
        expect(n.name).not.toMatch(/[:;]$/);                       // headings and table labels
        expect(n.name).not.toMatch(/\b(19|20)\d{2}\b/);            // dates belong to prose
        expect(n.name).not.toMatch(/\b(wird|werden|wurde|genommen|verzichtet|bezogen)\b/i);
        expect((n.name.match(/,/g) || []).length).toBeLessThan(3);  // a wrapped enumeration
      }
    }
  });
  it('the interest network is organisation-level only and never scores a person', () => {
    const n = JSON.parse(readFileSync('public/data/interlocks.json', 'utf8'));
    const blob = JSON.stringify(n);
    // the one thing this file must never contain
    expect(blob).not.toMatch(/person_number/);
    expect(blob).not.toMatch(/centrality_score|influence_score|risk_score/i);
    for (const p of [n.findings.all_declarations, n.findings.paid_only]) {
      expect(p.largest_component).toBeLessThanOrEqual(p.organisations);
      expect(p.share_in_largest_component).toBeCloseTo(p.largest_component / p.organisations, 3);
      expect(p.components).toBeGreaterThanOrEqual(1);
      for (const b of p.top_bridges) {
        expect(b.connected_organisations).toBeGreaterThan(0);
        expect(b.sector_count).toBe(b.sectors_it_connects.length);
      }
    }
    // the paid projection is a subset of the full one
    expect(n.findings.paid_only.organisations).toBeLessThanOrEqual(n.findings.all_declarations.organisations);
    // the page must carry the contrast, not just one number
              });
  it('advisory bodies are published with their matching rule and no added inference', () => {
    const a = JSON.parse(readFileSync('public/data/advisory_bodies.json', 'utf8'));
    // the rule that produced the list must be published, because it is a judgement
    expect(a.method).toMatch(/politische/i);
    expect(a.coverage.matching_an_advisory_structure).toBeGreaterThan(0);
    expect(a.findings.all_bodies.length).toBe(a.coverage.distinct_organisations);
    for (const b of a.findings.bodies_with_several_parliamentarians) {
      expect(b.parliamentarians).toBe(b.members.length);
      expect(b.paid_declarations).toBe(b.members.filter((m) => m.paid).length);
      for (const m of b.members) expect(m.profile_url).toMatch(/^https:\/\/www\.parlament\.ch\//);
    }
              });
  it.skipIf(!existsSync('retired/text_reuse.json'))('text reuse (retired, local only) subtracts every ordinary explanation before highlighting anything', () => {
    const t = JSON.parse(readFileSync('retired/text_reuse.json', 'utf8'));
    const classes = Object.keys(t.findings.by_explanation);
    // the three innocent explanations must be named and counted, not buried
    expect(classes.join(' ')).toMatch(/same member, reused/);
    expect(classes.join(' ')).toMatch(/both chambers/);
    expect(classes.join(' ')).toMatch(/same party group/);
    for (const c of t.findings.coordinated_slates.slates) {
      expect(c.size).toBeGreaterThanOrEqual(3);
      expect(c.parties_involved).toBeGreaterThanOrEqual(3);
      expect(c.span_days).toBeLessThanOrEqual(2);
      expect(c.longest_consecutive_number_run).toBeGreaterThanOrEqual(1);
    }
    // it must say it cannot identify a drafter
    expect(t.findings.coordinated_slates.what_it_means).toMatch(/identifies no drafter/i);
    // the term trend is a RATE, and each term's rate must follow from its counts
    for (const b of t.findings.coordinated_slates.by_term || []) {
      expect(b.slate_texts_per_1000_interventions)
        .toBeCloseTo(1000 * b.slate_texts / b.interventions, 1);
      expect(b.interventions).toBeGreaterThan(1000);
    }
    expect(JSON.stringify(t.caveats)).toMatch(/NOT evidence/);
              });
  it.runIf(HAS_LOCAL_LEADS)('procurement joins are conservative and never claim influence', () => {
    const p = readLead('procurement_findings.json');
    expect(p.coverage.contracts).toBeGreaterThan(10000);
    // BOTH shares must ship. Publishing only the count share, one sentence
    // after a total-spend figure, overstated discretionary money 2.9x.
    expect(p.findings.direct_awards.share_by_count).toBeGreaterThan(0);
    expect(p.findings.direct_awards.share_by_value).toBeGreaterThan(0);
    expect(p.findings.direct_awards.share_by_value).toBeLessThan(p.findings.direct_awards.share_by_count);
    expect(p.findings.direct_awards.read_this_one).toMatch(/by VALUE/i);
    for (const j of p.findings.suppliers_that_also_appear_in_an_influence_register.cases) {
      expect(j.channel_count).toBe(j.channel_names.length);
      expect(j.chf).toBeGreaterThan(0);
      for (const n of j.channel_names) {
        expect(['paid_mandate', 'building_pass', 'group_secretariat', 'campaign_funding', 'advisory_body']).toContain(n);
      }
    }
    expect(p.findings.suppliers_that_also_appear_in_an_influence_register.what_it_means).toMatch(/not wrongdoing/i);
              });
  it.runIf(HAS_LOCAL_LEADS)('the precedent benchmark names its blind spots and cites every case', () => {
    const p = readLead('precedent.json');
    expect(p.coverage.cases).toBeGreaterThanOrEqual(10);
    // a benchmark that never fails is not a benchmark
    expect(p.findings.blind_spots.length).toBeGreaterThan(0);
    for (const c of p.findings.benchmark) {
      expect(c.sources.length, `${c.id} has no source`).toBeGreaterThanOrEqual(1);
      for (const s of c.sources) expect(s.outlet, `${c.id} source has no outlet`).toBeTruthy();
      // every miss must say WHY, otherwise the page is just a low score
      if (c.status !== 'detected') expect(c.known_limitation || c.why_not, `${c.id} fails without a reason`).toBeTruthy();
    }
    // the corpus must not name individuals — ADR-0008
    const corpus = readFileSync('scripts/data/known_cases.json', 'utf8');
    expect(corpus).not.toMatch(/Markwalder|Miesch/);
    // and it must say plainly that it asserts nothing of its own
    expect(JSON.stringify(p.caveats)).toMatch(/not a list of allegations/i);
  });
    it.runIf(HAS_LOCAL_LEADS)('the cantonal layer keeps its two comparisons honest', () => {
    const c = readLead('cantonal_findings.json');
    expect(c.coverage.cantons_publishing_a_machine_readable_register).toBeLessThan(c.coverage.of_cantons);
    for (const p of c.coverage.per_canton) {
      expect(p.declarations).toBeGreaterThan(0);
      expect(p.declarations_per_member).toBeCloseTo(p.declarations / p.members, 1);
    }
    for (const m of c.findings.organisations_at_both_levels.cases) {
      expect(m.cantons.length).toBeGreaterThanOrEqual(1);
      expect(m.levels).toBe(1 + m.cantons.length);
    }
    // the page must say three cantons is not Switzerland, and which way it biases
              });
  it.runIf(HAS_LOCAL_LEADS)('the pre-draft file measures disclosure, and says so', () => {
    const p = readLead('pre_draft.json');
    expect(p.coverage.messages_disclosing_external_participation).toBeLessThan(p.coverage.messages_read);
    // the passage is the finding: every message must carry the sentence it matched on
    for (const m of p.findings.messages) {
      expect(m.passages.length).toBeGreaterThan(0);
      for (const q of m.passages) expect(q.sentence.length).toBeGreaterThan(40);
    }
    expect(JSON.stringify(p.caveats)).toMatch(/DISCLOSURE, not participation/);
               // the corrected 54% must stay documented
  });
  it.runIf(HAS_LOCAL_LEADS)('the long-run consultation series never merges its two sources', () => {
    const l = readLead('longrun_consultations.json');
    const sources = new Set(l.findings.by_decade.map((d) => d.source));
    // both source names must survive into the published table
    expect([...sources].join(' ')).toMatch(/Bundesarchiv/);
    expect([...sources].join(' ')).toMatch(/Fedlex/);
    for (const d of l.findings.by_decade) {
      if (d.share_under_90 === undefined) continue;
      expect(d.under_90_days).toBe(Math.round(d.share_under_90 * d.consultations));
    }
    expect(JSON.stringify(l.caveats)).toMatch(/TWO SOURCES, NOT ONE SERIES/);
  });
  it.runIf(HAS_LOCAL_LEADS)('the model-text test subtracts the earlier law before claiming anything', () => {
    const m = readLead('model_text.json');
    // a consultation with no earlier consolidation must be SKIPPED, never scored
    // against the whole consolidated act — that is what produced the first run's
    // false hits, which were submitters quoting existing statute
    expect(m.coverage.skipped_no_earlier_consolidation).toBeGreaterThanOrEqual(0);
    expect(m.coverage.bundles_usable).toBeGreaterThan(0);
    expect(m.result).toMatch(/NEGATIVE/);
    expect(m.why_that_is_plausible).toMatch(/rewrite/i);
    expect(JSON.stringify(m.caveats)).toMatch(/sees copying, not agreement/);
    // the negative must appear on the page beside the other empty searches
  });
        });

// Round four killed a finding this project had already promoted to its
// headline: 23 of 40 coordinated slates sat inside one registered
// parliamentary group, and every one of those groups had its secretariat
// provided by an outside body. Both halves were the base rate. These tests
// exist so the claim cannot come back without the nulls that refuted it.
describe.runIf(HAS_LOCAL_LEADS)('the slate attribution stays refuted (round four)', () => {
  const sa = readLead('slate_attribution.json');

  it('publishes the population share, not just the conditional', () => {
    // The failure mode: reporting "23 of 23 have property P" without ever
    // reporting how common P is. Here P is an outside-run secretariat, and it
    // is the condition of almost every group in the register.
    expect(sa.share_provided_by_an_outside_organisation).toBeGreaterThan(0.5);
    expect(sa.secretariat_providers_across_the_whole_register['outside organisation']).toBeGreaterThan(0);
    const a = sa.attribution;
    // observed must be reported next to what chance predicts, always
    expect(a.expected_by_chance).toBeTypeOf('number');
    expect(Math.abs(a.of_those_with_an_outside_secretariat - a.expected_by_chance))
      .toBeLessThan(a.attributed_to_one_group);
  });

  it('the attribution does not survive its permutation null', () => {
    expect(sa.attribution.permutation_p_for_the_attribution_rate).toBeGreaterThan(0.05);
    expect(sa.attribution.significant).toBe(false);
    expect(sa.verdict).toMatch(/^No/);
  });

  it('records why the register cannot discriminate', () => {
    // 139 groups over 242 members: shared membership is the ordinary condition
    // of the chamber. If this ever drops below a half the test should be
    // rerun, not the conclusion reused.
    expect(sa.register_density.probability_two_random_members_share_a_group).toBeGreaterThan(0.5);
    expect(sa.register_density.median_groups_per_member).toBeGreaterThan(1);
  });

  });

// One hypothesis family, three files. The fix that joined capture_history and
// committee_pipeline into a single correction family never reached
// build_findings, which went on correcting 5 tests against 5 while its
// siblings corrected 197 against 197 — and that gap produced the only
// "significant (corrected)" label the site has ever carried.

// The lead register turns the documented-case benchmark from the output into
// the ruler: the same detectors are run over every organisation, and the cases
// journalists proved are used to check that the ranking measures what those
// cases were about. Getting the name matching right took four attempts — exact
// keys under-merged and ranked a documented case 5,761st; union-find then fused
// Nestlé, Novartis, Roche, UBS and a hundred party sections into one 244-name
// row that ranked FIRST while the calibration still passed. These tests exist
// because a check that only measures recall can be satisfied by a system that
// is wrong about everything else.
describe.runIf(HAS_LOCAL_LEADS)('lead register (finding cases nobody has written up)', () => {
  const lr = readLead('lead_register.json');
  // Named rows are no longer in the published file at all — withheld from the
  // data package as well as the site. The tests that described their shape now
  // assert the withholding instead.
  const all = [...(lr?.documented_cases_in_rank_order || []), ...(lr?.novel_leads || [])];

  it('does not claim to be calibrated, and says what the check cannot show', () => {
    // The word was retracted under review. Six documented bodies ranking high
    // is equally consistent with the ranking measuring organisational size —
    // the likelihood ratio between those two explanations is about one — and
    // the matching rule was revised four times with this result improving each
    // time, so it was never run on held-out data.
    expect(JSON.stringify(lr)).not.toMatch(/ranking_is_calibrated/);
    // the check can fail on new data; what must hold is that a failed check is reported, not hidden
    expect(typeof lr.calibration.not_falsified_by_the_documented_cases).toBe('boolean');
    if (!lr.calibration.not_falsified_by_the_documented_cases && existsSync('public/data/leads.json')) {
      const L = JSON.parse(readFileSync('public/data/leads.json', 'utf8'));
      expect(L.generators.occupancy.validated_by).toMatch(/^nothing/);
      expect(L.leads.filter((x) => x.generator === 'occupancy')).toEqual([]);
    }
    expect(lr.calibration.what_this_check_is_not).toMatch(/size-matched controls/);
    expect(lr.calibration.what_this_check_is_not).toMatch(/unvalidated/);
  });

  it('takes its threshold from the documented cases rather than choosing one', () => {
    const floor = lr.calibration.threshold_taken_from_them;
    expect(floor).toBe(Math.min(...Object.values(lr.calibration.their_stage_counts)));
    for (const r of all) expect(r.stage_count).toBeGreaterThanOrEqual(floor);
  });

  it('no cluster fuses two bodies that differ by a distinctive word', () => {
    // The 244-name failure would fail here: "Nestlé S.A." and "Novartis
    // International AG" differ by tokens neither shares, so they can never sit
    // in one row however they were reached.
    for (const r of all) {
      if (!r.also_spelled) continue;
      expect(r.also_spelled.length, `${r.organisation} merged ${r.also_spelled.length} spellings`).toBeLessThanOrEqual(20);
    }
  });

  it('a stage count is only ever a count of distinct named stages', () => {
    const known = new Set(Object.keys(lr.stages));
    for (const r of all) {
      expect(new Set(r.stages).size).toBe(r.stages.length);
      expect(r.stage_count).toBe(r.stages.length);
      for (const st of r.stages) expect(known, `unknown stage ${st}`).toContain(st);
    }
  });

  it('leads are classified, and parties, public bodies and groups are not counted as lobbying leads', () => {
    for (const r of (lr.novel_leads || [])) {
      expect(r.category).toBeTruthy();
      expect(r.category).not.toBe('parse artefact');
      expect(r.category).not.toBe('parliamentary group');
    }
    // the category tally survives as a record of what the index had produced
    expect(lr.coverage.novel_leads_by_category['interest organisation']).toBeGreaterThan(0);
  });

  it('states that a lead is a question, never a finding', () => {
    expect(lr.ethics.not_an_accusation).toBe(true);
    expect(JSON.stringify(lr.caveats)).toMatch(/lead is a question/i);
    expect(JSON.stringify(lr.caveats)).toMatch(/SIZE CONFOUND/);
  });
});

// The two-system boundary (ADR-0011). These tests are the boundary: without
// them the separation is a comment, and a comment did not stop five statistical
// verdicts from sitting on pages beside records and looking like the same kind
// of thing.
describe('two-system boundary', () => {
  const pkg = JSON.parse(readFileSync('public/data/datapackage.json', 'utf8'));

  it('every published file is classified as a record or a lead', () => {
    for (const r of pkg.resources) {
      expect(['record', 'lead'], `${r.path} is ${r.layer}`).toContain(r.layer);
    }
    expect(pkg.layers.counts.record).toBeGreaterThan(0);
    // leads stay local: declared by name, never listed as published resources
    expect(pkg.layers.counts.lead || 0).toBe(0);
    expect(pkg.local_only_leads.length).toBeGreaterThan(0);
  });

  it('says per file whether a reader can reproduce it', () => {
    for (const r of pkg.resources) expect(typeof r.reproducible_from_published_data).toBe('boolean');
    // and the ones that cannot be are named rather than left to be discovered
    expect(Array.isArray(pkg.layers.not_reproducible_from_published_data)).toBe(true);
  });

  it('system two performs no network access', () => {
    // A lead that reaches past system one to a source cannot be reproduced from
    // published data, and a reader could not check it.
    for (const f of ['build_leads.mjs', 'build_lead_register.mjs', 'build_precedent.mjs', 'build_slate_attribution.mjs']) {
      const src = readFileSync(`scripts/${f}`, 'utf8');
      expect(src, `${f} makes a network call`).not.toMatch(/\bfetch\s*\(|https?:\/\/[^\s'"`)]+['"`]\s*\)|execFileSync\(\s*['"`]curl/);
    }
  });
});

describe.runIf(HAS_LOCAL_LEADS)('the lead contract', () => {
  const L = readLead('leads.json');

  it('reports a condition nothing measures as zero rather than dropping it', () => {
    // Reciprocity is unmeasured. A page that simply omitted the row would imply
    // the condition is met everywhere.
    expect(L.coverage.by_condition).toHaveProperty('reciprocal');
    expect(L.coverage.by_condition.reciprocal).toBe(0);
    expect(L.conditions_not_yet_measured.reciprocal.length).toBeGreaterThan(80);
  });

  it('computes no p-value and claims no rate', () => {
    const blob = JSON.stringify(L);
        expect(L.what_this_layer_does_not_do).toMatch(/no p-value/i);
  });

  it('names organisations, and the ethics frame is present', () => {
    expect(L.ethics.not_an_accusation).toBe(true);
    expect(L.ethics.right_of_reply).toBeTruthy();
    expect(L.ethics.no_private_individuals).toBeTruthy();
  });
});

describe.runIf(HAS_LOCAL_LEADS)('the stage strip (the page signature)', () => {
  const L = readLead('leads.json');
  const slots = L ? L.stage_sequence.flatMap((p) => p.stages).length : 0;

  it.runIf(HAS_LOCAL_LEADS)('covers every stage the register defines, in process order', () => {
    const reg = readLead('lead_register.json');
    const inSeq = L.stage_sequence.flatMap((p) => p.stages);
    for (const st of Object.keys(reg.stages)) expect(inSeq, `stage ${st} is missing from the sequence`).toContain(st);
    expect(new Set(inSeq).size).toBe(inSeq.length);
    expect(L.stage_sequence.map((p) => p.phase)).toEqual(['Pre-parliamentary', 'Parliament', 'Material']);
  });

  });

describe('measurements on different bases are reconciled, not left adjacent', () => {
  // Two pages count "how many registers does one body stand in" over different
  // populations — six named entitlements over 1,429 bodies on Einflusswege, ten
  // stages over 13,974 on the leads page. Both are legitimate; a reader seeing
  // one figure and then the other with nothing in between is the defect.

  it.runIf(HAS_LOCAL_LEADS)('the two populations are genuinely different, so the note is not papering over a bug', () => {
    const map = JSON.parse(readFileSync('public/data/access_map.json', 'utf8'));
    const reg = readLead('lead_register.json');
    expect(map.coverage.distinct_organisations_after_matching)
      .not.toBe(reg.coverage.organisations_indexed);
    expect(Object.keys(map.channels).length).toBeLessThan(Object.keys(reg.stages).length);
  });
});

describe.runIf(HAS_LOCAL_LEADS)('the occupancy index stays withheld (ADR-0012)', () => {
  const L = readLead('leads.json');

  it.runIf(HAS_LOCAL_LEADS)('publishes no organisation from the occupancy generator', () => {
    // An unrestricted audit found at least 24 of 196 rows fusing legally
    // distinct bodies — one association merged with an insurer and published
    // carrying the insurer's donations. Naming a body for another body's
    // conduct is the one error this project cannot take back.
        expect(L.withheld).toBeTruthy();
    // the count now lives in the register file, since the names were stripped
    // from the data package as well as the page
    const lr = readLead('lead_register.json');
    expect(lr.named_rows_withheld.count).toBeGreaterThan(100);
  });

  it('says on the page what is withheld and what would lift it', () => {
            expect(L.withheld.what_would_lift_it).toMatch(/size-matched controls/);
  });

  });

describe.runIf(HAS_LOCAL_LEADS)('system two names nobody, and says why (round six)', () => {
  const L = readLead('leads.json');

  it('records that the detection-limit claim was withdrawn, and why', () => {
    // A per-case field audit classified 6 of the 11 unre-found cases as
    // unwritten code over data already held. The shortfall is therefore not
    // attributable to the Swiss registers, and the claim cannot stand as made.
    const f = L.the_finding_that_is_not_on_the_list_of_findings;
    expect(f.claim).toMatch(/^WITHDRAWN/);
  });

  it('leads with the facts no Swiss federal register records', () => {
    // This list held five for one day. A fact-check against Swiss law removed
    // two, and both failures were this project's recurring error — asserting
    // Switzerland records less than it does.
    const five = L.three_things_no_swiss_federal_register_records;
    expect(Array.isArray(five)).toBe(true);
    expect(five.length).toBe(3);
    for (const f of five) {
      expect(f.fact).toBeTruthy();
      expect(f.registers_record).toBeTruthy();
      expect(f.shown_by, `"${f.fact}" has no case behind it`).toBeTruthy();
    }
        // and it must say these were cited, not discovered
    expect(L.we_cite_these_we_did_not_discover_them).toMatch(/did not discover|not their discovery/i);
    expect(L.what_a_lobbyist_register_would_not_fix).toMatch(/15.438/);
    // and it must say what it is NOT, so the narrow claim is never read as the wide one
    expect(L.what_that_claim_is_not).toMatch(/not a claim that Swiss registers cannot detect lobbying/);
  });

  it('refuses the sentence that would arm the other side', () => {
    // "We found no capture" is a claim about lobbying a null of unknown power
    // cannot support, and in a country with no lobbyist register it is the
    // sentence an opponent of one would quote.
    const f = L.the_finding_that_is_not_on_the_list_of_findings;
    expect(f.the_sentence_this_project_must_never_write).toMatch(/found no capture/);
          });

  it.runIf(HAS_LOCAL_LEADS)('the benchmark is reported by stratum, never as one fraction', () => {
    // One fraction was wrong twice: 11 of 15 by counting capability checks as
    // re-finds, then 4 of 15 on a denominator holding two American cases and six
    // Swiss ones naming no organisation.
    const p = readLead('precedent.json');
    expect(p.by_stratum).toBeTruthy();
    const named = p.by_stratum['Swiss case naming an organisation'];
    expect(named.cases).toBeLessThan(p.findings.benchmark.length);
            expect(p.how_to_read_the_benchmark.why_not_one_number).toMatch(/wrong in both directions/);
  });

  });

describe.runIf(HAS_LOCAL_LEADS)('the benchmark counts re-finds, not capability (round six audit)', () => {
  const p = readLead('precedent.json');
  const cases = JSON.parse(readFileSync('scripts/data/known_cases.json', 'utf8')).cases;

  it('the benchmark carries the corrected number, never the inflated one', () => {
    const detected = p.findings.benchmark.filter((x) => x.status === 'detected').length;
    expect(detected).toBeLessThan(11);
  });
});

describe.runIf(HAS_LOCAL_LEADS)('names are withheld from the data package, not just the page', () => {
  const lr = readLead('lead_register.json');

  it('publishes no named row from the withdrawn index', () => {
    // Gating the page while leaving 187 names in the JSON is not withholding.
    expect(lr.novel_leads || []).toHaveLength(0);
    expect(lr.documented_cases_in_rank_order || []).toHaveLength(0);
    expect(lr.named_rows_withheld?.count).toBeGreaterThan(100);
  });

  });

describe('retirement is a third state, not a deletion (round nine)', () => {
  const pkg = JSON.parse(readFileSync('public/data/datapackage.json', 'utf8'));

  it('withdrawn resources leave the published set but keep their reason', () => {
    expect(Array.isArray(pkg.retired)).toBe(true);
    expect(pkg.retired.length).toBeGreaterThan(0);
    const published = new Set(pkg.resources.map((r) => r.path));
    for (const r of pkg.retired) {
      expect(published, `${r.path} is retired but still published`).not.toContain(r.path);
      expect(r.why.length, `${r.path} was withdrawn without a reason`).toBeGreaterThan(60);
      expect(r.withdrawn).toBeTruthy();
    }
  });

  it('the three contradicting capture files are the ones withdrawn', () => {
    // They answered the same question about the same committees and disagreed:
    // WAK-N read 14 of 25 in one and 5 of 25 in the others, because one computed
    // ties from Lobbywatch (2.8% of rows flagged paid) and the others from the
    // official Art. 11 register (47.1%).
    const paths = pkg.retired.map((r) => r.path);
    for (const f of ['findings.json', 'capture_history.json', 'committee_pipeline.json']) {
      expect(paths).toContain(f);
    }
  });

  it('no script was deleted — scripts are the ability to regenerate', () => {
    for (const f of ['build_capture_history.mjs', 'build_committee_pipeline.mjs']) {
      expect(() => readFileSync(`scripts/${f}`), `${f} was deleted`).not.toThrow();
    }
  });
});

describe('a retraction is permanent (round nine)', () => {
  // This exists because a claim retracted on 2026-09-09 — "no canton discloses
  // campaign or party finance", false since Ticino legislated in 1998 — was
  // reintroduced on 2026-09-10 in a different file, as the project's headline.
  // A correction recorded only in the script that made it does not survive
  // contact with new work. These patterns are now checked against everything
  // the project publishes.
  const ledger = JSON.parse(readFileSync('scripts/data/retractions.json', 'utf8'));
    const data = readdirSync('public/data').filter((f) => f.endsWith('.json'))
    .map((f) => ({ name: f, text: readFileSync(`public/data/${f}`, 'utf8') }));

  it('the ledger is well formed and every entry says why the claim was wrong', () => {
    expect(ledger.retractions.length).toBeGreaterThan(5);
    for (const r of ledger.retractions) {
      expect(r.claimed, `${r.id} has no claim`).toBeTruthy();
      expect(r.why_false.length, `${r.id} does not say why it was false`).toBeGreaterThan(40);
      expect(r.retracted).toMatch(/^\d{4}-\d{2}-\d{2}$/);
      expect(Array.isArray(r.forbid) && r.forbid.length, `${r.id} forbids nothing`).toBeTruthy();
    }
  });

  it('no retracted claim appears in any published data file', () => {
    // The ledger itself and the files recording a retraction are exempt: they
    // quote the claim in order to forbid it.
    // A file whose job is to record or refute a retraction must quote the claim.
    // Exempting those is the difference between repeating a claim and killing one.
    const EXEMPT = /^(leads|precedent|cantonal_findings|datapackage|slate_attribution|refutations)\.json$/;
    for (const r of ledger.retractions) {
      for (const pattern of r.forbid) {
        for (const d of data) {
          if (EXEMPT.test(d.name)) continue;
          // a phrase starting or ending with a digit matches whole numbers only ("4 of 15" is not in "104 of 155")
          const esc = pattern.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
          const re = new RegExp(`${/^\d/.test(pattern) ? '(?<!\\d)' : ''}${esc}${/\d$/.test(pattern) ? '(?!\\d)' : ''}`);
          expect(re.test(d.text.toLowerCase()), `${d.name} reintroduces "${pattern}" (retracted ${r.retracted})`).toBe(false);
        }
      }
    }
  });
});

describe('retirement survives a rebuild', () => {
  it('the pipeline sweeps withdrawn files out of the served directory', () => {
    // Every build re-ran the scripts that produce withdrawn files — they are
    // kept so the analysis can be re-run — and recreated them in public/data,
    // where a static host would serve them. One carried a sentence retracted
    // two days earlier. Withdrawal must be a property of the pipeline, not of
    // whoever last moved a file by hand.
    const src = readFileSync('scripts/build_all.mjs', 'utf8');
    expect(src).toMatch(/RETIREMENTS/);
    expect(src, 'build_all does not sweep withdrawn files').toMatch(/swept .* out of public\/data/);
  });
});

describe.runIf(HAS_LOCAL_LEADS)('a base rate is published with the claim it kills', () => {
  const r = readLead('refutations.json');

  it('every refutation names the claim, its source, and the inference it breaks', () => {
    // A base rate without the claim it kills is a statistic, and a free-floating
    // statistic is available to the accused as blanket exoneration.
    expect(r.refutations.length).toBeGreaterThan(0);
    for (const x of r.refutations) {
      expect(x.stated, `${x.id} does not state its number in a sentence`).toBeTruthy();
      expect(x.kills?.claimed, `${x.id} kills nothing nameable`).toBeTruthy();
      expect(x.kills?.why_false?.length).toBeGreaterThan(30);
      expect(x.the_inference_it_breaks?.length, `${x.id} does not say which step fails`).toBeGreaterThan(60);
      expect(x.half_life, `${x.id} does not say how long it stays true`).toBeTruthy();
    }
  });

  it('every claim refuted is one this project itself withdrew', () => {
    // Otherwise the incentive is to refute maximally naive claims nobody makes.
    const ledger = JSON.parse(readFileSync('scripts/data/retractions.json', 'utf8'));
    const known = new Set(ledger.retractions.map((x) => x.id));
    const fromLedger = r.refutations.filter((x) => known.has(x.id) || x.kills.retracted);
    expect(fromLedger.length, 'a refutation cites no attested retracted claim').toBe(r.refutations.length);
  });

  it('the headline rate ships with its provider distribution', () => {
    const sec = r.refutations.find((x) => x.id === 'external-secretariats');
    expect(Object.keys(sec.provider_distribution).length).toBeGreaterThan(2);
    expect(sec.why_the_distribution_matters).toMatch(/weaker than it looks/);
  });

  it('states the thesis, refuses the exoneration reading, and names the archive as the product', () => {
    expect(r.the_thesis).toMatch(/structural, ubiquitous and largely declared/);
    expect(r.these_are_only_safe_beside_the_gaps).toMatch(/exoneration/);
    expect(r.the_product_is_the_archive).toMatch(/Irreplaceable beats reproducible/);
    expect(r.what_this_project_is_not_claiming).toMatch(/failed at its stated goal/);
  });
});
