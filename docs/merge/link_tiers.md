# Link tiers for cross-source organisation links

A cluster of organisation mentions that spans two or more `source_id`s is a cross-source link. Every such cluster carries `EntityCluster.link_tier` (also `link_tier` in `build/resolution/cross_source_links_<mode>.json` and in the `link_tiers` block of `<mode>.json`, written by `core/scripts/resolve_merged.py`).

| tier | rule | publishable |
|---|---|---|
| `anchored` | A stable key ties at least two sources together: a Zefix UID whose register names equal every label of the cluster (`uid_link = exact`), or one source anchor carried by every member mention, spanning two sources. | yes |
| `exact` | All labels reduce to the identical normalised name (legal-form words and spellings canonicalised, address and parenthetical acronym dropped) and the legal forms stated are compatible (AG = SA, GmbH = Sàrl; AG vs GmbH is not). | yes |
| `fuzzy` | Anything else the resolver merged (`orgmatch.same_body` containment, probabilistic merge). | no, internal lead only |

## Why

* The UID oracle (audit_orgmatch.md) can verify only firms and foundations that carry a spelled-out register name. Of 200 sampled cross-source clusters 197 were unverifiable and the 3 verifiable ones were false merges. Associations, the bulk of the interest register, cannot be checked at all.
* An identical normalised name is precise by construction: no similarity judgement is involved, so the failure mode is a genuine homonym, not a matcher error. Differing stated legal forms drop the link to `fuzzy`.
* Fuzzy links stay unpublished until a second oracle (Lobbywatch organisation ids, address/website agreement, hand adjudication by someone who did not build the resolver) yields a verified sample whose lower confidence bound supports release.

Rule 1 of CLAUDE.md and ADR-0012 still apply: a tier is a property of the organisation link, never evidence about a person.

## Blocking rules (resolver, `orgmatch.blocked`)

Applied inside `same_body`, so they also prevent fuzzy merges: (a) a lone shared distinctive token that is a surname (lexicon from `harvest/public/data/{former_members,politicians}.json` last names, plus any token following dotted initials) blocks when the names otherwise differ; (b) two stated legal forms of different class block unless the name tokens are identical; (c) different leading initials before the same surname block.

## Tightening after the UID oracle (2026-12-01)

The UID oracle (uid_oracle.md) refuted one anchored cluster: "Verband Kantonspolizei Thurgau" had been merged into the UID of its Sterbekasse through a similarity match. Two rules now apply. A UID cluster is anchored only if every label equals one of the register's names for that UID after normalisation. A source-anchored cluster is anchored only if every member mention carries the same anchor. Six clusters moved from anchored to fuzzy; some of them are probably correct (address suffixes, "Hauptsitz") but are no longer published until verified.
