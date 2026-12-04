# Corrections

Every claim this project has published and then retracted, and every correction made to the published data or prose, with the date and the reason. Corrections are never silent: a correction that changes a number or a sentence appears here. To report an error, see the Datasheet in each release bundle.

A retracted sentence is forbidden in published text; the publication rules fail the release if one reappears. The copy of this log in the release bundle quotes retracted sentences only to refute them; the web pages show a placeholder instead.

## Retractions (from the retraction ledger)

These entries come from the project's retraction ledger, which the publication rules check before every release.

### chamber-ratifies-committee-decides

- Retracted: 2026-09-09
- Claimed: The chamber ratifies; the committee decides <!-- st-rules: quotes-retraction -->
- Why it is false: The chamber ratifies the parliamentary group. Retracted after practitioner review. <!-- st-rules: quotes-retraction -->

### council-of-states-no-rollcalls

- Retracted: 2026-09-09
- Claimed: The Council of States publishes no per-member roll-calls — a limitation of Swiss transparency <!-- st-rules: quotes-retraction -->
- Why it is false: Electronic voting since March 2014; all votes published as name lists since 28 February 2022. Only a database is missing. The limitation is ours. <!-- st-rules: quotes-retraction -->

### no-canton-discloses-finance

- Retracted: 2026-09-09
- Claimed: No Swiss canton discloses campaign or party finance <!-- st-rules: quotes-retraction -->
- Why it is false: Ticino legislated in 1998, Geneva 1999, Neuchâtel 2014, Fribourg and Schwyz 2018, Schaffhausen 2020 — before the Confederation. <!-- st-rules: quotes-retraction -->
- Reintroduced as: 'Campaign and party money before 2022' published 2026-09-10 as a thing no Swiss register records. Same error, different file. <!-- st-rules: quotes-retraction -->

### benchmark-eleven-of-fifteen

- Retracted: 2026-09-10
- Claimed: Our detectors re-find 11 of 15 documented cases <!-- st-rules: quotes-retraction -->
- Why it is false: Seven of the eleven were capability checks — the detector produced rows — or a sector-label match; two were marked found against case notes saying the case was outside the data. <!-- st-rules: quotes-retraction -->

### ranking-is-calibrated

- Retracted: 2026-09-10
- Claimed: The ranking is calibrated against the documented cases <!-- st-rules: quotes-retraction -->
- Why it is false: Six prominent bodies ranking high is equally consistent with the ranking measuring organisational size; no size-matched controls were run, and the matching rule was revised four times with the result improving each time. <!-- st-rules: quotes-retraction -->

### slate-secretariats

- Retracted: 2026-09-10
- Claimed: A statement that every attributed slate had an outside-run group secretariat, presented as a finding about those slates.
- Why it is false: An outside-run secretariat is the normal case for parliamentary groups, not a feature of the slates. Among the 23 attributed slates, 19 had one, which is about what chance predicts from the share across all registered groups (19.4). The statement described the base rate, not a finding.

### benchmark-single-fraction

- Retracted: 2026-09-11
- Claimed: 4 of 15 <!-- st-rules: quotes-retraction -->
- Why it is false: The denominator holds two American cases and six Swiss cases naming no organisation, for which a name-based re-find is not defined. Reported per stratum instead. <!-- st-rules: quotes-retraction -->

### no-pre-draft-roster

- Retracted: 2026-09-11
- Claimed: No roster of a department's pre-draft working group is registered <!-- st-rules: quotes-retraction -->
- Why it is false: Extra-parliamentary commissions are a public register under Art. 57a–57f RVOG and Art. 8k RVOV, published at admin.ch with members and, since 2016, their interest ties. The claim holds only for informal ad-hoc groups that are not APK. <!-- st-rules: quotes-retraction -->

### registers-cannot-detect-capture

- Retracted: 2026-09-11
- Claimed: These registers cannot detect capture prospectively <!-- st-rules: quotes-retraction -->
- Why it is false: A per-case field audit classified 6 of 11 unre-found cases as unwritten code over data already held. The shortfall is not attributable to the registers, and 'cannot' is a universal the evidence does not support. <!-- st-rules: quotes-retraction -->

### travel-unregistered

- Retracted: 2026-09-11
- Claimed: Gifts, travel and hospitality are recorded nowhere <!-- st-rules: quotes-retraction -->
- Why it is false: Art. 9a V-PIB mandates a public register of parliamentary organs' foreign travel — destination, purpose, participants, annual cost. Gifts and hospitality remain unregistered; travel does not. <!-- st-rules: quotes-retraction -->

## Corrections made in the merge (2026-12-01)

These corrections were made while the two predecessor projects were merged into this one.

### wp7-person-influence-scores-removed

- Date: 2026-12-01
- What: Per-person influence fields were removed from the published data: the impact, impact rank and lobby influence figures on person-linked records, the influence score per person, and the party loyalty score.
- Why: The project does not score or rank individuals. The fields combined third-party ratings under our own weights, which is a score. The share of a member's votes cast with their group was first kept as a descriptive figure with its denominator; that decision was reversed later (see the corrections after this release). Lobbywatch's organisation-level rating may appear only on organisations, labelled as a third-party field.
- Where: harvest/public/data/mandates.json, organizations.json, politicians.json; harvest/scripts/build_local_data.mjs; harvest/scripts/lib/metrics.mjs

### wp7-readme-parliamentary-groups-count

- Date: 2026-12-01
- What: README said 132 parliamentary groups; the data holds 139 (132 subject groups and 7 bilateral groups). Corrected to state both.
- Why: The number had drifted from the published data on parliamentary groups.
- Where: harvest/README.md

### wp7-readme-unmentioned-respondents

- Date: 2026-12-01
- What: README stated that 44.5% of consultation submissions are never mentioned outside the list of names. Replaced by 51.6% of respondents appearing only in a result report's list of names (48.4% discussed), on 1’595 comparable respondent slots, cantons excluded.
- Why: The earlier figure used a different denominator than the measurement now published; the corrected sentence names its denominator.
- Where: harvest/README.md

### wp7-readme-committee-density-headline

- Date: 2026-12-01
- What: README headline that business handled this term goes to a committee a median 1.57 times denser in paid ties to its own subject than the chamber was removed.
- Why: The ratio is a per-sector median and was presented as one headline figure. The README now points to the pipeline page where it is reported per sector.
- Where: harvest/README.md

### wp7-readme-benchmark-fraction

- Date: 2026-12-01
- What: The project README summarised the re-finding of documented Swiss cases as one fraction over all cases and made a broader claim about techniques no watchdog can see. It now states separately: re-finding by name is defined for the 7 Swiss cases that name an organisation, and 4 of those are re-found; the other 8 documented cases are reported on their own and not folded into one fraction.
- Why: One fraction mixed cases for which re-finding could not be defined. The retraction ledger forbids the earlier wording.
- Where: harvest/README.md

### wp7-readme-retraction-quotes-marked

- Date: 2026-12-01
- What: README lines that quote retracted sentences in order to refute them were marked with the rule opt-out marker, and the retired observatory workflow was removed. <!-- st-rules: quotes-retraction -->
- Why: The publication rules scan README prose against the retraction ledger; a quoted refutation must be marked, otherwise it reads as a reintroduction. <!-- st-rules: quotes-retraction -->
- Where: harvest/README.md; harvest/.github/workflows/observatory.yml (removed)

### private-individuals-removed-from-register-derived-data

- Date: 2026-12-01
- What: Published data named private individuals. The building-pass history listed 613 distinct pass holders (963 holder entries across 757 pairs of sponsoring member and employer that appear in at least three captured versions of the register, plus 91 in a top-40 excerpt). The access-history findings repeated 47 of them (30 pairs), the group findings 25, the procurement findings 12, and the watch digest carried 79 pass-holder rows. The register of parliamentary groups gave the name of the secretariat contact for 139 groups and an e-mail address for 137, and in 3 groups a personal e-mail address had been recorded as the hosting organisation. Holder and contact names and the personal part of e-mail addresses are removed; only counts of holders, the sponsoring member, the employer or hosting organisation and the e-mail domain remain.
- Why: The project's rule on private individuals and the change to the building-pass register already withheld private holders in the current pass data; the derived files re-published them. The 3 e-mail "hosts" also counted as outside organisations, so the share of groups with an outside-run secretariat moves from 84.2% to 82.0% (139 groups) and the host count from 105 to 102.
- Where: harvest/public/data (badge_history, access_history_findings, group_findings, procurement_findings, parl_groups, watch_digest, access_map, lead_register, refutations, slate_attribution) and the pages einfluss.html, gruppen.html, spuren.html; producers fetch_badge_history, fetch_parl_groups, watch and the build scripts; new rule `private-persons`.

### interest-representative-holders-withheld

- Date: 2026-12-01
- What: The 195 building-pass holders registered as interest representatives are no longer named in the published pass data; the type of pass, the employer and the sponsoring member remain. The 84.2% secretariat base rate cited elsewhere in this log is 82.0% after the earlier correction (3 of 139 groups had a personal e-mail as host).
- Why: They are named by one register only (the building-pass register under Art. 69 ParlG); a person is named only on facts that two registers state outright. The publication rule on private persons now has no exemption for them.
- Where: harvest/public/data/badges.json, datapackage.json, harvest/scripts/lib/badge_parse.mjs, watch.mjs (pass key no longer uses the holder), rules/st_rules/private_persons.py, docs/STRATEGY.md, docs/gaps/README.md.

## Corrections after this release

### wp28-natural-person-suppliers-withheld

- Date: 2026-12-02
- What: The federal procurement file named natural persons and sole traders as suppliers of federal contracts. A supplier name is now kept only when it names a legal person (a domestic or foreign legal form), a public body or armed force (including foreign governments), a consortium or joint venture, an association, foundation, aid organisation or university. Names without such a marker are withheld when they look like a natural person: a given name next to a surname or initial, a title or trade role, or a short personal name without a business word; a trade name that opens with a given name is withheld as well. When in doubt the name is withheld. Result: 944 of 30’624 contracts (728 distinct supplier names, CHF 224’100’817 of CHF 29’209’346’075) carry no supplier name, with postcode and place also dropped; the file records both counts. A first version of this filter (2 December) withheld 3’214 contracts worth CHF 12.46 bn, because it also caught consortia, foreign governments and foreign firms; it was replaced on 3 December.
- Why: The project promises that sole-trader suppliers are never published. Withheld rows are never merged into one supplier.
- Where: harvest/public/data/procurement.json, procurement_findings.json, lead_register.json, leads.json; harvest/scripts/fetch_procurement.mjs, lib/procurement_privacy.mjs; adapters/st_adapters/sources/money.py (a withheld row keeps its contract and awarding unit, no supplier node).

### wp28-simap-authority-contact-details-removed

- Date: 2026-12-02
- What: In the simap notice files (platform and archive) the authority label sometimes carried an e-mail address (one named person's work address), a telephone number, a postal box or a street address. They are removed from 159 notices (151 and 8); only the body's name stays. Trailing blanks in 1,000 further labels were trimmed.
- Why: A procuring body is named, not located, and a personal work e-mail is a private person's contact detail. The publication rule on contact details now also scans compressed data files and the ledger snapshot and flags street addresses and postal boxes in authority labels.
- Where: harvest/public/data/simap_awards*.json.gz; harvest/scripts/lib/scrub.mjs (`scrubAuthority`), fetch_simap.mjs, fetch_simap_archive.mjs; rules/st_rules/contact_details.py.

### wp28-per-person-metrics-removed

- Date: 2026-12-02
- What: Removed the group-alignment rate, the number of votes behind it and the voting-attendance figure from the member file (200 of 254 members carried an alignment rate); removed the list of longest-standing pass relationships sorted by duration from the building-pass history (the full list of pairs is now ordered by employer and member, not by years); withdrew the access-history findings, which paired members with organisations by overlapping names, and deleted their producer.
- Why: The project does not score or rank persons. A per-member alignment figure, an attendance figure and a longest-standing list are ranking handles on named people; the earlier decision to keep the alignment rate is reversed. The name-overlap pairing was an inference about named persons that no register states. A new publication rule now fails the release on such figures.
- Where: harvest/public/data/politicians.json, badge_history.json, datapackage.json; harvest/scripts/build_local_data.mjs, fetch_badge_history.mjs, lib/layers.mjs; rules/st_rules/person_metrics.py, layers.json; harvest/docs/decisions/0016.

### wp31-procurement-supplier-contact-tails-cut

- Date: 2026-12-03
- What: Kept supplier names in the federal procurement file sometimes named a natural person as a contact after the company ("<company> c/o <person>" or "<company> - <person>"). Names are now cut at such contact phrases, and a trailing segment that names a person is dropped. No kept supplier name contains a contact person any more.
- Why: A person named only as a company's contact is a private person, and no register states anything about them that the project could publish.
- Where: harvest/public/data/procurement.json, datapackage.json; harvest/scripts/lib/procurement_privacy.mjs, lib/person_names.mjs, lib/first_names.txt; the ledger labels follow from the regenerated data.

### wp31-simap-authority-persons-withheld

- Date: 2026-12-03
- What: In the simap notice files (platform and archive), some procuring-party labels were only a natural person (a private individual tendering a contract, given as a name or as initials) or ended with a contact person. Such labels are now withheld (30 notices on the platform file, 62 in the archive), and contact-person endings are cut from 22 further labels.
- Why: A private person as procuring party, or a contact person in the label, is neither a legal person nor a public body; the project publishes neither.
- Where: harvest/public/data/simap_awards.json.gz, simap_awards_archive.json.gz; harvest/scripts/lib/scrub.mjs (`scrubAuthority`), lib/person_authority.mjs, fetch_simap.mjs, fetch_simap_archive.mjs.

### wp31-person-leaderboards-removed

- Date: 2026-12-03
- What: Removed the list of the 15 members of parliament with the most parliamentary-group seats, sorted by count, from the group findings, and an empty list of the same kind from the disclosure findings, together with the code that produced them. The publication rule against per-person figures now also catches such lists and scores on pairs of named persons.
- Why: A list of named members sorted by a count is a ranking of persons, which the project does not publish.
- Where: harvest/public/data/group_findings.json, disclosure_findings.json; harvest/scripts/build_group_findings.mjs, build_disclosure_findings.mjs; rules/st_rules/person_metrics.py and tests.

### wp31-text-reuse-withdrawn

- Date: 2026-12-03
- What: The text-reuse file is withdrawn from the published data. It listed 753 cross-party pairs and 514 same-member pairs of named members of parliament with a similarity score for their interventions. No version without names is published; no measurement or page of this site used the file.
- Why: Similarity scores on pairs of named persons amount to a ranking of persons, which the project does not publish.
- Where: harvest/public/data/text_reuse.json, datapackage.json; harvest/scripts/lib/layers.mjs, build_text_reuse.mjs, build_slate_attribution.mjs, build_datapackage.mjs, findings.test.mjs; rules/st_rules/layers.json.

### wp31-consultation-respondents-private-persons-withheld

- Date: 2026-12-03
- What: The consultation respondents file listed private individuals who answered federal consultations (58 distinct names). They are removed from the name lists and only counted; organisation counts and category totals are recomputed (distinct respondents fall from 1’405 to 1’347).
- Why: Private individuals are not organisations, and no register states more about them than that they submitted an answer.
- Where: harvest/public/data/respondents.json; harvest/scripts/lib/respondent_privacy.mjs, build_respondents.mjs.

### wp32-supplier-names-strict-rule

- Date: 2026-12-03
- What: A third privacy audit still found about 80 natural persons among some 1,700 reviewed supplier names of federal contracts: initials such as "C.M.", sole-trader wording in English and French, and contact persons written after a legal form. A supplier or authority name is now published only when it carries a clear marker of an organisation (a legal form, a public body, a consortium, an association, a foundation, a university, a hospital); every name without such a marker is withheld, however harmless it looks. Anything written after the last legal form of a name (a contact, a branch) is cut. Contracts with a withheld supplier rose from 944 (CHF 224.1 million) to 1,734 (CHF 492.1 million), 1.7 % of the CHF 29.2 billion in the file; 818 of those contracts (CHF 273.7 million) are newly withheld. About 80 clearly organisational names without a legal form (for example Energie Wasser Bern, Swiss TPH) were put on an explicit list and stay public. The cantonal and municipal award notices follow the same rule for suppliers, and authority labels that were persons or pairs of persons are withheld (49 of 22,221 notices, and 71 of 24,614 in the archive).
- Why: The project promises that natural persons and sole traders are never published. A test that guesses whether a name looks like a person lets some through; a rule that asks for a positive marker does not.
- Where: the federal procurement file, the two cantonal and municipal award files, the supplier findings, and the rule's tests.

### wp32-no-member-named-next-to-supplier

- Date: 2026-12-03
- What: The supplier findings named members of parliament next to suppliers (for example as holders of a paid mandate or sponsors of a building pass). The link between a supplier and a register organisation is made by comparing names; no identifier that both registers state is involved. The members are no longer named; only the number of paid mandates and building passes per organisation is shown.
- Why: A person is named only on facts that two registers state outright, and a name match is not that.
- Where: the supplier findings.

### wp32-person-scores-removed-from-legacy-data

- Date: 2026-12-03
- What: The data of the earlier SwissLobby application still held named scores of persons: 60 pairs of members with their voting agreement, 200 pairs with their number of jointly signed items, and authored and co-signed counts for each of 239 members. These are removed, together with the views that ranked persons: the list of members holding the most mandates, the most active members per sector, the closest voting pairs, the most similar members, the named interlock pairs on the front page, the persons with the highest network position and the page on co-signing. Voting agreement is now given per pair of parties, and legislative activity as totals per topic and type. The publication rules now also scan this data and flag pairs of named persons carrying a number.
- Why: The project does not score or rank persons.
- Where: the earlier application's data, programme and web pages.

### longitudinal-participation-lists-removed

- Date: 2026-12-04
- What: The longitudinal analysis file listed, for each legislative term, the five members with the lowest share of recorded votes, by person number. That is a ranking of persons. The lists are removed; the file now gives only the distribution of participation per term (number of members, 10th percentile, quartiles, median). Two empty sections that rested on the withdrawn tie-vote bloc analysis (bloc replication, pivotal votes) are removed as well, and the file no longer reads the retired findings file, so it is reproducible from published data again. The publication rules now treat such lists as a violation.
- Why: The project does not score or rank persons. A low participation share also has reasons no register records (illness, parental leave, council presidency).
- Where: harvest/public/data/longitudinal.json, harvest/scripts/build_longitudinal.mjs; rules/st_rules/person_metrics.py, person_ranking.py.
