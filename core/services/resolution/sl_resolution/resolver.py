"""Entity resolution orchestrator.

Pipeline per entity type:
  1. **Collect** every distinct mention (from entity + relationship observations in the ledger).
  2. **Deterministic anchoring** — mentions sharing a source anchor (UID, PersonNumber) or an
     identical normalized label collapse into the same seed group with confidence 1.0 / 0.9.
  3. **Probabilistic linking** — for PERSON and organisation types, generate candidate pairs via
     phonetic blocking, score them (Fellegi–Sunter), auto-merge above the band, queue the rest.
  4. **Assign canonical IDs** deterministically (uuid5 of the sorted member keys) so reconciliation
     is reproducible.

Resolution never destroys source identities: a cluster records its member mention keys and every
merge's evidence, so any merge can be undone and the graph rebuilt.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from uuid import UUID

from sl_ledger import ObservationLedger
from sl_provenance import ObservedNode
from sl_schema import ORG_TYPES, Lang, LangString, NodeType

from sl_resolution import stable_ids as _sid
from sl_resolution.cluster import ConfidenceBands, ReviewItem, UnionFind
from sl_resolution.orgmatch import keys as body_keys
from sl_resolution.orgmatch import legal_form
from sl_resolution.orgmatch import same_body
from sl_resolution.scoring import (
    FellegiSunterScorer,
    build_org_scorer,
    build_person_scorer,
)
from sl_resolution.text import cologne, fold, normalize_org, normalize_person, surname_token
from sl_resolution.zefix import UID_SCHEME, ZefixIndex, ZefixMatch, resolve_org

_NS = uuid.UUID("5b6f7d2e-0000-4000-8000-5731734f4242")  # stable namespace for canonical ids

# Shared org-type set (single definition in the schema) so resolution and analytics agree.
_ORG_TYPES = ORG_TYPES

# When the SAME organisation is observed under different node types (the parliament interest
# register tags GastroSuisse as both ASSOCIATION and the generic ORGANIZATION), we pick one
# canonical type. Specific beats generic: ORGANIZATION is the catch-all and ranks last.
_ORG_TYPE_PRIORITY: tuple[NodeType, ...] = (
    NodeType.COMPANY,
    NodeType.FOUNDATION,
    NodeType.ASSOCIATION,
    NodeType.AGENCY,
    NodeType.ORGANIZATION,
)


def _canonical_org_type(types: list[NodeType]) -> NodeType:
    """Majority vote across the merged mentions; ties broken toward the more specific type."""
    counts = Counter(types)

    def rank(t: NodeType) -> tuple[int, int]:
        try:
            p = _ORG_TYPE_PRIORITY.index(t)
        except ValueError:
            p = len(_ORG_TYPE_PRIORITY)
        return (counts[t], -p)

    return max(counts, key=rank)


def _normalized(node_type: NodeType, label: str) -> str:
    if node_type is NodeType.PERSON:
        return normalize_person(label)
    if node_type in _ORG_TYPES:
        return normalize_org(label)
    return fold(label)


def mention_key(node: ObservedNode) -> str:
    """Stable identity used both when collecting mentions and when looking one up later.

    Anchored mentions key on their anchor; unanchored on type + normalized label. This is the
    join key between Tier-1 observations and Tier-2 canonical entities.
    """
    if node.source_key_scheme and node.source_key:
        return f"{node.source_key_scheme}={node.source_key}"
    return f"{node.type.value}|{_normalized(node.type, node.label)}"


def person_features(label: str, *, birth: str = "", canton: str = "") -> dict[str, str]:
    """Comparison features for a person mention. Shared by the resolver and the eval harness."""
    return {
        "full_norm": normalize_person(label),
        "surname_phon": cologne(surname_token(label)),
        "birth_year": (birth or "")[:4],
        "canton": fold(canton or ""),
    }


def org_features(label: str) -> dict[str, str]:
    """Comparison features for an organisation mention."""
    name = normalize_org(label)
    return {"name_norm": name, "name_phon": cologne(name.split()[0] if name else "")}


LINK_TIERS = ("anchored", "exact", "fuzzy")
PUBLISHABLE_TIERS = frozenset({"anchored", "exact"})


def link_tier(cluster: EntityCluster, members: list[Mention]) -> str:
    """Tier of a cross-source organisation cluster.

    * ``anchored``: a stable key ties >= 2 sources together — a Zefix UID (the cluster was
      matched to the register) or the same source anchor carried by mentions of >= 2 sources.
    * ``exact``: every label has the identical normalised name (legal forms canonicalised) and
      the legal forms stated are compatible (AG == SA, GmbH == Sarl; AG vs GmbH is not).
    * ``fuzzy``: anything else the resolver merged (orgmatch containment, probabilistic).
    """
    if cluster.anchor_id:
        if cluster.anchor_scheme == UID_SCHEME:
            # Only when every label equals a register name of that UID; a similarity match
            # merged "Verband Kantonspolizei Thurgau" into its Sterbekasse (uid_oracle.md).
            if cluster.attributes.get("uid_link") == "exact":
                return "anchored"
        anchor = (cluster.anchor_scheme, cluster.anchor_id)
        # Every member must carry the anchor: a cluster that merged a second, differently
        # anchored (or unanchored) mention by name is not tied together by a stable key.
        # UID oracle (docs/merge/uid_oracle.md) found such a merge in the anchored tier.
        if all(m.anchor == anchor for m in members) and len(
            {s for m in members for s in m.source_ids}
        ) >= 2:
            return "anchored"
    labels = [lbl for lbl in cluster.aliases if lbl]
    if labels and len({normalize_org(lbl) for lbl in labels}) == 1 and normalize_org(labels[0]):
        forms = {f for lbl in labels if (f := legal_form(lbl))}
        if len(forms) <= 1:
            return "exact"
    return "fuzzy"


@dataclass
class Mention:
    key: str
    type: NodeType
    labels_by_lang: dict[Lang, str] = field(default_factory=dict)
    all_labels: set[str] = field(default_factory=set)
    anchor: tuple[str, str] | None = None
    attributes: dict[str, str] = field(default_factory=dict)
    source_ids: set[str] = field(default_factory=set)

    def features(self) -> dict[str, str]:
        best = next(iter(self.all_labels), "")
        if self.type is NodeType.PERSON:
            return person_features(
                best,
                birth=self.attributes.get("date_of_birth", ""),
                canton=self.attributes.get("canton", ""),
            )
        return org_features(best)


@dataclass
class EntityCluster:
    id: UUID
    type: NodeType
    member_keys: tuple[str, ...]
    canonical_name: LangString
    aliases: tuple[str, ...]
    anchor_scheme: str | None
    anchor_id: str | None
    confidence: float
    attributes: dict[str, str] = field(default_factory=dict)
    # Stable-id audit (see sl_resolution.stable_ids): the readable key the id was derived from, and
    # ids other schemes would have given this cluster (so a pre-anchoring id can be redirected).
    stable_key: str = ""
    alt_ids: tuple[UUID, ...] = ()
    # Link-tier policy (docs/merge/link_tiers.md): sources contributing mentions, and for an
    # organisation cluster spanning >= 2 sources, "anchored" / "exact" / "fuzzy" ("" otherwise).
    source_ids: tuple[str, ...] = ()
    link_tier: str = ""


@dataclass
class ResolutionResult:
    clusters: list[EntityCluster]
    review_queue: list[ReviewItem]
    _key_to_cluster: dict[str, UUID]

    def canonical_id(self, node: ObservedNode) -> UUID | None:
        return self._key_to_cluster.get(mention_key(node))

    def cluster(self, cluster_id: UUID) -> EntityCluster | None:
        return next((c for c in self.clusters if c.id == cluster_id), None)


class EntityResolver:
    def __init__(
        self,
        *,
        bands: ConfidenceBands | None = None,
        person_scorer: FellegiSunterScorer | None = None,
        org_scorer: FellegiSunterScorer | None = None,
        org_index: ZefixIndex | None = None,
        uid_threshold: float = 0.92,
        body_match: bool = False,
        stable_ids: bool = True,
        body_max_df: int = 40,
    ) -> None:
        self._bands = bands or ConfidenceBands()
        self._person_scorer = person_scorer or build_person_scorer()
        self._org_scorer = org_scorer or build_org_scorer()
        # Optional Zefix index: when supplied, organisation clusters are anchored to their UID
        # and clusters sharing a UID are merged (gold-standard org dedup).
        self._org_index = org_index
        self._uid_threshold = uid_threshold
        # Cross-register conservative org matching (orgmatch.same_body); opt-in, see
        # _unify_orgs_by_body. ``body_max_df`` caps the block size per distinctive token.
        self._body_match = body_match
        self._stable_ids = stable_ids
        self._body_max_df = body_max_df

    # --- collection ---
    def extract_mentions(self, ledger: ObservationLedger) -> dict[str, Mention]:
        mentions: dict[str, Mention] = {}

        def add(node: ObservedNode, source_id: str) -> None:
            key = mention_key(node)
            m = mentions.get(key)
            if m is None:
                m = Mention(key=key, type=node.type)
                if node.source_key_scheme and node.source_key:
                    m.anchor = (node.source_key_scheme, node.source_key)
                mentions[key] = m
            m.all_labels.add(node.label)
            if node.lang and node.label:
                m.labels_by_lang.setdefault(node.lang, node.label)
            m.attributes.update(node.attributes)
            m.source_ids.add(source_id)

        for eo in ledger.iter_entities():
            add(eo.node, eo.source_id)
        for obs in ledger.iter_all():
            add(obs.subject, obs.source_id)
            add(obs.object, obs.source_id)
        return mentions

    # --- main entry ---
    def resolve(self, ledger: ObservationLedger) -> ResolutionResult:
        mentions = self.extract_mentions(ledger)
        by_type: dict[NodeType, list[Mention]] = defaultdict(list)
        for m in mentions.values():
            by_type[m.type].append(m)

        clusters: list[EntityCluster] = []
        review: list[ReviewItem] = []
        key_to_cluster: dict[str, UUID] = {}

        for node_type, group in by_type.items():
            scorer = (
                self._person_scorer
                if node_type is NodeType.PERSON
                else self._org_scorer
                if node_type in _ORG_TYPES
                else None
            )
            uf, queued = self._link(group, scorer)
            review.extend(queued)
            for members in uf.groups().values():
                cluster = self._build_cluster(node_type, [group[i] for i in members])
                clusters.append(cluster)
                for mk in cluster.member_keys:
                    key_to_cluster[mk] = cluster.id

        # Type-agnostic merge first: the same org tagged under different node types (generic
        # ORGANIZATION vs specific ASSOCIATION) would otherwise sit in different by-type groups
        # and never be compared. UID anchoring (if available) then runs on the merged clusters.
        clusters, key_to_cluster = self._unify_orgs_by_name(clusters, key_to_cluster)
        if self._body_match:
            clusters, key_to_cluster = self._unify_orgs_by_body(clusters, key_to_cluster)
        if self._org_index is not None:
            clusters, key_to_cluster = self._unify_orgs_by_uid(clusters, key_to_cluster)
        if self._stable_ids:
            clusters, key_to_cluster = self._assign_stable_ids(clusters, key_to_cluster)

        self._assign_link_tiers(clusters, mentions)
        return ResolutionResult(
            clusters=clusters, review_queue=review, _key_to_cluster=key_to_cluster
        )

    # --- link tiers (publication eligibility of cross-source organisation links) ---
    @staticmethod
    def _assign_link_tiers(
        clusters: list[EntityCluster], mentions: dict[str, Mention]
    ) -> None:
        for c in clusters:
            members = [mentions[mk] for mk in c.member_keys if mk in mentions]
            c.source_ids = tuple(sorted({s for m in members for s in m.source_ids}))
            c.link_tier = (
                link_tier(c, members) if c.type in _ORG_TYPES and len(c.source_ids) >= 2 else ""
            )

    # --- type-agnostic exact-name unification ---
    def _unify_orgs_by_name(
        self, clusters: list[EntityCluster], key_to_cluster: dict[str, UUID]
    ) -> tuple[list[EntityCluster], dict[str, UUID]]:
        """Merge unanchored org clusters whose normalized canonical names are identical, even
        across node types. Exact normalized-name equality is a strong deterministic signal, so
        this stays conservative — distinct names (Gemeinde- vs Gewerbeverband) never collide."""
        groups: dict[str, list[int]] = defaultdict(list)
        for i, c in enumerate(clusters):
            if c.type in _ORG_TYPES and c.anchor_id is None:
                name = c.canonical_name.preferred() or (c.aliases[0] if c.aliases else "")
                norm = normalize_org(name)
                if norm:
                    groups[norm].append(i)

        merged_idx = {i for idxs in groups.values() if len(idxs) > 1 for i in idxs}
        out: list[EntityCluster] = [c for i, c in enumerate(clusters) if i not in merged_idx]
        new_map = dict(key_to_cluster)
        for norm, idxs in groups.items():
            if len(idxs) < 2:
                continue
            members = [clusters[i] for i in idxs]
            merged = self._merge_named_org_clusters(members, norm)
            out.append(merged)
            for c in members:
                for mk in c.member_keys:
                    new_map[mk] = merged.id
        return out, new_map

    def _merge_named_org_clusters(
        self, members: list[EntityCluster], norm: str
    ) -> EntityCluster:
        member_keys = tuple(sorted({mk for c in members for mk in c.member_keys}))
        values: dict[Lang, str] = {}
        for c in members:
            for lang, label in c.canonical_name.values.items():
                values.setdefault(lang, label)
        aliases = tuple(sorted({a for c in members for a in c.aliases}))
        attributes: dict[str, str] = {}
        for c in members:
            attributes.update(c.attributes)
        return EntityCluster(
            id=uuid.uuid5(_NS, f"org-name:{norm}"),
            type=_canonical_org_type([c.type for c in members]),
            member_keys=member_keys,
            canonical_name=LangString(values=values),
            aliases=aliases,
            anchor_scheme=None,
            anchor_id=None,
            confidence=0.95,  # deterministic exact-name match, just shy of an anchored UID
            attributes=attributes,
        )

    # --- conservative cross-register body matching (port of orgmatch.mjs) ---
    def _unify_orgs_by_body(
        self, clusters: list[EntityCluster], key_to_cluster: dict[str, UUID]
    ) -> tuple[list[EntityCluster], dict[str, UUID]]:
        """Merge unanchored org clusters that ``orgmatch.same_body`` judges the same body.

        Candidates share a distinctive key token (tokens occurring in more than ``body_max_df``
        clusters are too common to block on). Merging is greedy complete-linkage: two groups join
        only if EVERY label of one is ``same_body`` with EVERY label of the other, so a chain
        A~B~C never merges A with C unless A~C. Deterministic (sorted candidate order).
        """
        idxs = [
            i for i, c in enumerate(clusters) if c.type in _ORG_TYPES and c.anchor_id is None
        ]
        labels: dict[int, tuple[str, ...]] = {}
        for i in idxs:
            c = clusters[i]
            pool = sorted({*c.aliases, *c.canonical_name.values.values()}, key=lambda x: (len(x), x))
            labels[i] = tuple(pool[:6])
        tokens_of: dict[int, set[str]] = {i: set().union(*(body_keys(x) for x in labels[i])) if labels[i] else set() for i in idxs}  # noqa: E501
        index: dict[str, list[int]] = defaultdict(list)
        for i in idxs:
            for t in tokens_of[i]:
                index[t].append(i)

        # Tokens carried by more than ``body_max_df`` clusters ("ingenieure", "kommission") do not
        # identify anything: they neither generate candidate pairs nor justify a match alone.
        common = frozenset(t for t, ms in index.items() if len(ms) > self._body_max_df)
        pairs: set[tuple[int, int]] = set()
        for t, members in index.items():
            if t in common:
                continue
            for a in range(len(members)):
                for b in range(a + 1, len(members)):
                    pairs.add((members[a], members[b]))

        def compatible(xs: tuple[str, ...], ys: tuple[str, ...]) -> bool:
            return all(same_body(x, y, common=common) for x in xs for y in ys)

        group_of = {i: i for i in idxs}
        group_labels: dict[int, tuple[str, ...]] = {i: labels[i] for i in idxs}
        group_members: dict[int, list[int]] = {i: [i] for i in idxs}
        for i, j in sorted(pairs):
            gi, gj = group_of[i], group_of[j]
            if gi == gj:
                continue
            if not any(same_body(x, y, common=common) for x in labels[i] for y in labels[j]):
                continue
            if not compatible(group_labels[gi], group_labels[gj]):
                continue
            keep, drop = (gi, gj) if gi < gj else (gj, gi)
            for m in group_members[drop]:
                group_of[m] = keep
            group_members[keep].extend(group_members.pop(drop))
            group_labels[keep] = tuple(sorted({*group_labels[keep], *group_labels.pop(drop)}))[:12]

        merged_groups = {g: ms for g, ms in group_members.items() if len(ms) > 1}
        if not merged_groups:
            return clusters, key_to_cluster
        absorbed = {m for ms in merged_groups.values() for m in ms}
        out: list[EntityCluster] = [c for i, c in enumerate(clusters) if i not in absorbed]
        new_map = dict(key_to_cluster)
        for ms in merged_groups.values():
            members = [clusters[m] for m in sorted(ms)]
            norm = min(n for c in members for a in (c.aliases or ("",)) if (n := normalize_org(a)))
            merged = self._merge_named_org_clusters(members, f"body:{norm}")
            merged.confidence = 0.9  # conservative rule match, below exact-name (0.95)
            out.append(merged)
            for c in members:
                for mk in c.member_keys:
                    new_map[mk] = merged.id
        return out, new_map

    # --- stable canonical ids ---
    def _assign_stable_ids(
        self, clusters: list[EntityCluster], key_to_cluster: dict[str, UUID]
    ) -> tuple[list[EntityCluster], dict[str, UUID]]:
        old_to_new: dict[UUID, UUID] = {}
        taken: dict[str, EntityCluster] = {}
        for c in sorted(clusters, key=lambda c: c.member_keys):
            nk = _sid.name_key(c.type, c.aliases, _normalized)
            if c.anchor_scheme and c.anchor_id:
                key = _sid.anchor_key(c.type, c.anchor_scheme, c.anchor_id)
                alt = _sid.id_for_key(nk) if nk else None
            else:
                key = nk or f"{_sid.id_class(c.type)}|member={c.member_keys[0]}"
                alt = None
            if key in taken:
                key = f"{key}#{c.member_keys[0]}"
            taken[key] = c
            old = c.id
            c.id = _sid.id_for_key(key)
            c.stable_key = key
            c.alt_ids = (alt,) if alt and alt != c.id else ()
            old_to_new[old] = c.id
        return clusters, {mk: old_to_new.get(cid, cid) for mk, cid in key_to_cluster.items()}

    # --- Zefix UID anchoring + merge ---
    def _unify_orgs_by_uid(
        self, clusters: list[EntityCluster], key_to_cluster: dict[str, UUID]
    ) -> tuple[list[EntityCluster], dict[str, UUID]]:
        assert self._org_index is not None
        match_of: dict[int, ZefixMatch] = {}
        for i, c in enumerate(clusters):
            if c.type in _ORG_TYPES and c.anchor_id is None:
                name = c.canonical_name.preferred() or (c.aliases[0] if c.aliases else "")
                m = resolve_org(name, self._org_index, threshold=self._uid_threshold)
                if m is not None:
                    match_of[i] = m

        by_uid: dict[str, list[int]] = defaultdict(list)
        for i, m in match_of.items():
            by_uid[m.record.uid].append(i)

        out: list[EntityCluster] = [c for i, c in enumerate(clusters) if i not in match_of]
        new_map = dict(key_to_cluster)
        for uid, idxs in by_uid.items():
            members = [clusters[i] for i in idxs]
            merged = self._merge_org_clusters(members, uid, match_of[idxs[0]])
            out.append(merged)
            for c in members:
                for mk in c.member_keys:
                    new_map[mk] = merged.id
        return out, new_map

    def _merge_org_clusters(
        self, members: list[EntityCluster], uid: str, match: ZefixMatch
    ) -> EntityCluster:
        member_keys = tuple(sorted({mk for c in members for mk in c.member_keys}))
        values: dict[Lang, str] = {}
        for c in members:
            for lang, label in c.canonical_name.values.items():
                values.setdefault(lang, label)
        if not values:
            values = {Lang.DE: match.record.name}
        aliases = tuple(sorted({a for c in members for a in c.aliases} | {match.record.name}))
        attributes: dict[str, str] = {}
        for c in members:
            attributes.update(c.attributes)
        register_names = {normalize_org(n) for n in match.record.all_names} - {""}
        member_labels = {normalize_org(a) for c in members for a in c.aliases} - {""}
        attributes["uid_link"] = "exact" if member_labels <= register_names else "similar"
        return EntityCluster(
            id=uuid.uuid5(_NS, f"uid:{uid}"),
            type=members[0].type,
            member_keys=member_keys,
            canonical_name=LangString(values=values),
            aliases=aliases,
            anchor_scheme=UID_SCHEME,
            anchor_id=uid,
            confidence=round(match.score, 4),
            attributes=attributes,
        )

    # --- probabilistic linking within a type ---
    def _link(
        self, group: list[Mention], scorer: FellegiSunterScorer | None
    ) -> tuple[UnionFind, list[ReviewItem]]:
        uf = UnionFind(len(group))
        review: list[ReviewItem] = []
        if scorer is None or len(group) < 2:
            return uf, review

        # Block to avoid O(n^2): only compare mentions sharing a blocking key.
        blocks: dict[str, list[int]] = defaultdict(list)
        for i, m in enumerate(group):
            blocks[self._block_key(m)].append(i)

        for idxs in blocks.values():
            for a in range(len(idxs)):
                for b in range(a + 1, len(idxs)):
                    i, j = idxs[a], idxs[b]
                    fa, fb = group[i].features(), group[j].features()
                    s = scorer.score(fa, fb)
                    if s.probability >= self._bands.auto_merge:
                        uf.union(i, j)
                    elif s.probability >= self._bands.review_low:
                        review.append(
                            ReviewItem(
                                left=group[i].key,
                                right=group[j].key,
                                probability=s.probability,
                                weight=s.weight,
                                contributions=s.contributions,
                            )
                        )
        return uf, review

    @staticmethod
    def _block_key(m: Mention) -> str:
        best = next(iter(m.all_labels), "")
        if m.type is NodeType.PERSON:
            return cologne(surname_token(best)) or "?"
        name = normalize_org(best)
        return (cologne(name.split()[0]) if name else "?") or "?"

    def _build_cluster(self, node_type: NodeType, members: list[Mention]) -> EntityCluster:
        member_keys = tuple(sorted(m.key for m in members))
        cid = uuid.uuid5(_NS, "|".join(member_keys))
        anchored = next((m for m in members if m.anchor), None)

        values: dict[Lang, str] = {}
        for m in members:
            for lang, label in m.labels_by_lang.items():
                values.setdefault(lang, label)
        if not values:
            best = next((next(iter(m.all_labels)) for m in members if m.all_labels), "")
            values = {Lang.DE: best}

        aliases = tuple(sorted({lbl for m in members for lbl in m.all_labels}))
        attributes: dict[str, str] = {}
        for m in members:
            attributes.update(m.attributes)

        if anchored:
            confidence = 1.0
        elif len(members) == 1:
            confidence = 0.9  # single observed mention, no merge performed
        else:
            confidence = self._bands.auto_merge  # merged probabilistically at/above band

        return EntityCluster(
            id=cid,
            type=node_type,
            member_keys=member_keys,
            canonical_name=LangString(values=values),
            aliases=aliases,
            anchor_scheme=anchored.anchor[0] if anchored else None,
            anchor_id=anchored.anchor[1] if anchored else None,
            confidence=confidence,
            attributes=attributes,
        )
