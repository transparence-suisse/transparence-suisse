// The two-system contract, in one place.
//
// This project is two systems and was not built as two. Thirty scripts wrote
// into one directory and every page read whatever it liked, so a statistical
// verdict could sit on a page beside a record and look like the same kind of
// thing. It did, and that is how five flagships shipped before review killed
// them. The separation below is therefore not documentation — it is checked.
//
//   source  raw harvest into db/. Network-bound. Never published.
//   record  SYSTEM ONE, the transparency layer. Published facts with
//           provenance. It assembles, joins and timestamps; it selects nothing
//           and concludes nothing. A record is what a reader could have got
//           from the state, plus what the state overwrites and we kept.
//   lead    SYSTEM TWO, the watchdog. Reads ONLY record files. It selects,
//           matches against documented technique, ranks by corroboration and
//           compares over time. Every output is a question with named
//           evidence, never a verdict.
//
// The direction of the arrow is the whole point: System two may never reach
// past System one to a raw source, because then its claims could not be
// reproduced from published data (ADR-0003), and a reader could not check it.

export const RECORD = 'record';
export const LEAD = 'lead';

// A third state. The inventory auditor was handed a binary and returned one:
// 43 of 68 resources deleted. A dissenter showed the criterion was circular
// (pages cut first, then files cut for being orphaned by that cut) and that
// most of the condemned files are RECORDS carrying no inference field at all —
// they cannot have failed a significance threshold, because they never ran a
// test. Deleting them would also destroy the evidence for the project's own
// conclusion that these registers cannot produce threshold-clearing results.
//
// So: published / retired / deleted. A retired file keeps its data and its
// provenance, leaves the site's dependency graph, and says why it was withdrawn.
// Scripts are never deleted — a script is the ability to regenerate, and this
// project has reversed itself eight times.
export const RETIRED = 'retired';


// Vocabulary a record file may not use. A record that calls something
// significant, or a capture, or suspicious, has stopped being a record.
export const VERDICT_WORDS = [
  'significant', 'p_value', 'bonferroni', 'capture', 'captured', 'suspicious',
  'undue', 'wrongdoing', 'scandal', 'corrupt',
];

export const LAYERS = {
  // ---- SYSTEM ONE: the record ---------------------------------------------
  '_meta.json': RECORD,
  '_retrieved.json': RECORD, // download date of each file the ledger reads (release/st_release/retrieved.py)
  'politicians.json': RECORD,
  'political_parties.json': RETIRED,
  'person_party_history.json': RECORD,
  'person_committee_history.json': RECORD,
  'former_members.json': RECORD,
  'person_interest.json': RECORD,
  'occupations.json': RECORD,
  'committees.json': RECORD,
  'committee_memberships.json': RECORD,
  'organizations.json': RECORD,
  'interest_groups.json': RETIRED,
  'mandates.json': RECORD,
  'sectors.json': RETIRED,
  'parl_groups.json': RECORD,
  'badges.json': RECORD,
  'badge_history.json': RECORD,
  'advisory_bodies.json': RECORD,
  'cantonal_interests.json': RECORD,
  'consultations.json': RECORD,
  'consultation_documents.json': RECORD,
  'consultation_structure.json': RECORD,
  'consultation_outcomes.json': RETIRED,
  'historic_consultations.json': RECORD,
  'respondents.json': RECORD,
  'participation.json': RECORD,
  'preconsultations.json': RECORD,
  'business_outcomes.json': RECORD,
  'procurement.json': RECORD,
  'subsidies.json': RECORD,
  'simap_awards.json.gz': RECORD,
  'simap_awards_archive.json.gz': RECORD,
  'finance_disclosures.json': RECORD,
  'party_finance.json': RETIRED,
  // KEPT and promoted. Nothing reads it today, but SHAB's free XML endpoint
  // carries commercial-register officer names, functions and company UIDs with
  // no authentication — the forward tripwire for the one remaining route to a
  // novel finding (ADR-0013). The project's own note calling this an access
  // problem "one API key away" was false.
  'doc_provenance.json': RECORD,
  'access_map.json': RECORD,
  'interlocks.json': RECORD,
  'longitudinal.json': RECORD,
  'vote_records.json': RECORD,
  'parliamentary_votes.json': RECORD,
  'vote_records_full.csv.gz': RECORD,
  'vote_records_p47.csv.gz': RECORD,
  'vote_records_p48.csv.gz': RECORD,
  'vote_records_p49.csv.gz': RECORD,
  'vote_records_p50.csv.gz': RECORD,
  'vote_records_p51.csv.gz': RECORD,
  'parliamentary_votes_all.csv.gz': RECORD,

  // ---- SYSTEM TWO: the leads ----------------------------------------------
  'leads.json': LEAD,
  'refutations.json': LEAD,      // base rates welded to the claims they killed                 // the unified feed — what a journalist reads
  'precedent.json': LEAD,             // does this match a technique someone proved?
  'lead_register.json': LEAD,         // who occupies the most stages at once?
  'watch_digest.json': LEAD,          // what changed since the last run?
  'register_changes.json': LEAD,      // interest declarations added/removed between two register snapshots (fetch_register.mjs)
  // RETIRED 2026-09-11. These three answer the same question about the same
  // committees and disagree with each other: WAK-N reads 14 of 25 members in
  // findings.json and 5 of 25 in the other two. The cause is the source.
  // build_findings.mjs computes ties from the scraped Lobbywatch mandates
  // (2.8% of rows carry a paid flag); its two siblings use the official Art. 11
  // register (47.1%). build_capture_history.mjs's own header explains why it
  // abandoned Lobbywatch — "a thin, inconsistent slice" against "the legally
  // mandated primary source" — and that fix never reached build_findings, which
  // is the one the front page rendered.
  //
  // Repairing it would only make three files agree that nothing was found: 0 of
  // 202 tests clear any candidate threshold, and one committee test could not
  // have produced a positive result at any observed value. The scripts stay, so
  // the diagnosis can be re-run; the outputs leave the published set.
  'findings.json': RETIRED,
  'capture_history.json': RETIRED,
  'committee_pipeline.json': RETIRED,
  'access_findings.json': RETIRED,
  'access_history_findings.json': RETIRED,   // WP28, 2026-12-02
  'cantonal_findings.json': LEAD,
  'disclosure_findings.json': LEAD,
  'finance_findings.json': LEAD,
  'group_findings.json': LEAD,
  'occupation_findings.json': LEAD,
  'procurement_findings.json': LEAD,
  'rapporteur_findings.json': RETIRED,
  'engagement.json': LEAD,
  'participation_gap.json': LEAD,
  'longrun_consultations.json': LEAD,
  'model_text.json': LEAD,
  'pre_draft.json': LEAD,
  'private_standards.json': LEAD,
  'text_reuse.json': RETIRED,   // WP31, 2026-12-03
  'slate_attribution.json': LEAD,
};

export const layerOf = (file) => LAYERS[file] ?? null;
export const filesIn = (layer) => Object.keys(LAYERS).filter((f) => LAYERS[f] === layer);
// A retired file keeps its data and its provenance and leaves the published set.
// It is never deleted: a deletion makes a retraction permanent, and this project
// has reversed itself repeatedly — including reversing a deletion decision.
export const RETIREMENTS = {
  'rapporteur_findings.json': "Produced by build_rapporteur_findings.mjs and read by nothing. The script is kept.",
  'consultation_outcomes.json': "Produced by build_consultation_outcomes.mjs and read by nothing. The script is kept.",
  'access_findings.json': "Produced by build_access_findings.mjs and read by nothing — no page renders it. The script is kept.",
  'access_history_findings.json': "Withdrawn 2026-12-02 (WP28 privacy audit). It paired named members with the organisations their passes were sponsored for by overlapping names, which is an inference about named persons that no register states (rule 1). The producer script was deleted.",
  'text_reuse.json': "Withdrawn 2026-12-03 (WP31 privacy audit). It listed 753 pairs of named members with a similarity score and 514 'same member, reused' pairs: pairwise scores on named persons (rule 1). The aggregate slate counts that slate_attribution.json needs are read from harvest/retired/text_reuse.json by its producer; the producers write there.",
  'interest_groups.json': "Orphan: produced by no script, read by none. Superseded by the official Art. 11 register in person_interest.json.",
  'party_finance.json': "Orphan: produced by no script, read by none. Superseded by finance_disclosures.json, which is the EFK register.",
  'political_parties.json': "Orphan: produced by no script, read by none. Superseded by politicians.json, which carries party per member.",
  'sectors.json': "Produced by no script and read by none — an orphan from an earlier pipeline the manifest still advertised. Retired rather than deleted: a file nothing can regenerate is irreplaceable.",
  'findings.json': 'Computed from the scraped Lobbywatch mandates, the source its own sibling scripts rejected as "a thin, inconsistent slice"; it disagreed with them on the same committees and nothing in it survived correction.',
  'capture_history.json': 'Zero of 24 committee-term cells clear the corrected threshold, and one test could not have produced a positive result at any value.',
  'committee_pipeline.json': 'Zero of 173 rooms clear the corrected threshold. Its framing sentence — "the chamber ratifies; the committee decides" — was separately retracted.',
};

// Every lead must answer these four questions or it is not publishable. The
// fourth is the one this project learned the hard way: a claim that never
// states what would explain it innocently has not been tested, and the
// parliamentary-group finding died on exactly that omission.
export const LEAD_CONTRACT = [
  'conditions',             // which of ADR-0009's conditions it speaks to — a LIST.
                            // It was a single value, and that produced a page
                            // asserting "Condition: plural" directly above a
                            // retrieval path saying the VISIBILITY condition was
                            // unmet for the same body. A lead bears on every
                            // condition its own evidence bears on.
  'evidence',               // the record rows, each linkable
  'retrieval_path',         // how many registers, joins and manual matches — ADR-0009's Visible test
  'innocent_explanation',   // what would explain this without any interest acting
];
