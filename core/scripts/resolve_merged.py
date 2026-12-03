"""Resolve the merged multi-source ledger and report entity-resolution statistics.

    python core/scripts/resolve_merged.py --ledger build/ledger.json --out build/resolution

Build the ledger first (``python -m st_adapters.cli --out build/ledger.json``, adapters/).

Two runs over the same ledger:
  * ``baseline`` : the resolver as shipped (name/FS clustering only; ids = hash of member keys).
  * ``improved`` : (1) label-only badge-sponsor PERSON subjects anchored to
    ``parliament/PersonNumber`` by exact normalised name + seat-period overlap
    (``sl_resolution.person_anchor``), (2) conservative cross-register org matching
    (``sl_resolution.orgmatch``), (3) stable canonical ids, (4) optional offline Zefix UID index
    from ``core/data/zefix_uids.json``. No network access.

Writes ``<out>/<mode>.json`` (statistics) and ``<out>/samples.json`` (merged-cluster samples for
manual precision review).
"""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path

from _bootstrap import REPO  # noqa: F401 — wires sys.path for the workspace packages
from sl_ledger import ObservationLedger, load_ledger
from sl_provenance import ObservedNode
from sl_resolution import (
    EntityResolver,
    InMemoryZefixIndex,
    ResolutionResult,
    ZefixRecord,
    mention_key,
)
from sl_schema import ORG_TYPES, NodeType

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "harvest" / "public" / "data"

INTEREST_SOURCES = {
    "parliament_odata",
    "lobbywatch",
    "cantonal_interest_registers",
    "parl_access_register",
    "internet_archive",
    "parl_groups_register",
}
ROLES = ("procurement_supplier", "efk_donor", "consultation_respondent", "consultation_invitee", "interest_register")


def _load(path: Path):
    return json.loads(path.read_text())


def build_directory(ledger: ObservationLedger):
    from sl_resolution.person_anchor import PersonDirectory

    return PersonDirectory.build(
        politicians=_load(DATA / "politicians.json"),
        person_interest=_load(DATA / "person_interest.json"),
        party_history=_load(DATA / "person_party_history.json"),
        committee_history=_load(DATA / "person_committee_history.json"),
        wikidata_spine=_load(ROOT / "harvest" / "scripts" / "data" / "wikidata_spine.json")["spine"],
        ledger=ledger,
    )


def org_roles(ledger: ObservationLedger) -> dict[str, set[str]]:
    """mention key -> set of roles an organisation mention plays in the source registers."""
    roles: dict[str, set[str]] = defaultdict(set)

    def add(node: ObservedNode, role: str) -> None:
        if node.type in ORG_TYPES:
            roles[mention_key(node)].add(role)

    for eo in ledger.iter_entities():
        if eo.source_id == "bkb_procurement":
            add(eo.node, "procurement_supplier")
    for o in ledger.iter_all():
        sid, pred = o.source_id, o.predicate.value
        if sid == "efk_political_finance" and pred == "CONTRIBUTED_TO":
            add(o.subject, "efk_donor")
        elif sid == "fedlex" and pred == "RESPONDED_TO":
            add(o.subject, "consultation_respondent")
        elif sid == "fedlex" and pred == "INVITED_TO":
            add(o.subject, "consultation_invitee")
        elif sid in INTEREST_SOURCES:
            add(o.subject, "interest_register")
            add(o.object, "interest_register")
    return roles


def person_stats(ledger: ObservationLedger, result: ResolutionResult) -> dict:
    mentions = EntityResolver().extract_mentions(ledger)
    persons = [m for m in mentions.values() if m.type is NodeType.PERSON]
    anchored = [m for m in persons if m.anchor]
    clusters = [c for c in result.clusters if c.type is NodeType.PERSON]
    named_anchored = {m.anchor[1] for m in anchored if m.anchor and any(not a.isdigit() for a in m.all_labels)}
    ia_label_only = Counter()
    for o in ledger.iter_all():
        if o.source_id == "internet_archive" and o.subject.type is NodeType.PERSON:
            ia_label_only["with_anchor" if o.subject.source_key else "label_only"] += 1
    return {
        "person_mentions": len(persons),
        "person_mentions_anchored_PersonNumber": len(anchored),
        "person_mentions_label_only": len(persons) - len(anchored),
        "person_clusters": len(clusters),
        "person_anchors_with_a_real_name": len(named_anchored),
        "internet_archive_sponsor_observations": dict(ia_label_only),
    }


def org_stats(ledger: ObservationLedger, result: ResolutionResult, roles: dict[str, set[str]]) -> dict:
    mentions = EntityResolver().extract_mentions(ledger)
    org_mentions = [m for m in mentions.values() if m.type in ORG_TYPES]
    org_clusters = [c for c in result.clusters if c.type in ORG_TYPES]
    sizes = Counter()
    for c in org_clusters:
        n = len(c.member_keys)
        sizes["1" if n == 1 else "2" if n == 2 else "3-5" if n <= 5 else "6-10" if n <= 10 else "11+"] += 1
    anchored = [c for c in org_clusters if c.anchor_id]
    # cluster-level role sets
    cl_roles: dict = defaultdict(set)
    for c in org_clusters:
        for mk in c.member_keys:
            cl_roles[c.id] |= roles.get(mk, set())
    both = Counter()
    for rs in cl_roles.values():
        for a in ROLES:
            for b in ROLES:
                if a < b and a in rs and b in rs:
                    both[f"{a} + {b}"] += 1
    multi = sum(1 for rs in cl_roles.values() if len(rs) >= 2)
    per_role = Counter(r for rs in cl_roles.values() for r in rs)
    # same figure at mention level, i.e. what an unresolved join would see
    mention_role = Counter(r for m in org_mentions for r in roles.get(m.key, set()))
    return {
        "org_type_mentions": len(org_mentions),
        "org_mentions_by_type": dict(Counter(m.type.value for m in org_mentions)),
        "org_mentions_anchored_UID": sum(1 for m in org_mentions if m.anchor),
        "org_clusters": len(org_clusters),
        "org_clusters_anchored_UID": len(anchored),
        "org_mentions_in_UID_clusters": sum(len(c.member_keys) for c in anchored),
        "org_cluster_size_distribution": dict(sizes),
        "org_clusters_with_merged_mentions": sum(1 for c in org_clusters if len(c.member_keys) > 1),
        "largest_org_cluster": max((len(c.member_keys) for c in org_clusters), default=0),
        "clusters_per_role": dict(per_role),
        "mentions_per_role": dict(mention_role),
        "clusters_with_two_or_more_roles": multi,
        "role_pair_clusters": dict(both),
    }


def link_tier_stats(result: ResolutionResult, roles: dict[str, set[str]]) -> dict:
    """Cross-source (>= 2 source_ids) organisation clusters by link tier, with role-pair counts.

    Only ``anchored`` and ``exact`` are publishable; ``fuzzy`` is an internal lead.
    """
    tiers = ("anchored", "exact", "fuzzy")
    cross = [c for c in result.clusters if c.type in ORG_TYPES and len(c.source_ids) >= 2]
    pairs = {
        "interest_register + procurement_supplier": ("interest_register", "procurement_supplier"),
        "consultation_invitee + procurement_supplier": ("consultation_invitee", "procurement_supplier"),
        "efk_donor + procurement_supplier": ("efk_donor", "procurement_supplier"),
        "efk_donor + interest_register": ("efk_donor", "interest_register"),
    }
    by_tier = {t: 0 for t in tiers}
    role_pairs = {name: {t: 0 for t in tiers} for name in pairs}
    for c in cross:
        by_tier[c.link_tier] += 1
        rs: set[str] = set()
        for mk in c.member_keys:
            rs |= roles.get(mk, set())
        for name, (a, b) in pairs.items():
            if a in rs and b in rs:
                role_pairs[name][c.link_tier] += 1
    return {
        "cross_source_org_clusters": len(cross),
        "by_tier": by_tier,
        "publishable": sum(by_tier[t] for t in ("anchored", "exact")),
        "role_pairs_by_tier": role_pairs,
    }


def cross_source_links(result: ResolutionResult, roles: dict[str, set[str]]) -> list[dict]:
    """Every cross-source org cluster with its tier (``fuzzy`` rows are internal leads)."""
    rows = []
    for c in sorted(result.clusters, key=lambda c: str(c.id)):
        if c.type in ORG_TYPES and len(c.source_ids) >= 2:
            rs: set[str] = set()
            for mk in c.member_keys:
                rs |= roles.get(mk, set())
            rows.append(
                {
                    "id": str(c.id),
                    "link_tier": c.link_tier,
                    "publishable": c.link_tier in ("anchored", "exact"),
                    "anchor": f"{c.anchor_scheme}={c.anchor_id}" if c.anchor_id else None,
                    "source_ids": list(c.source_ids),
                    "roles": sorted(rs),
                    "labels": list(c.aliases[:10]),
                }
            )
    return rows


def top_ambiguous(result: ResolutionResult, roles: dict[str, set[str]], n: int = 20) -> list[dict]:
    """Largest merged org clusters, ranked by number of distinct raw labels (merge breadth)."""
    review_touch: Counter = Counter()
    for item in result.review_queue:
        for k in (item.left, item.right):
            cid = result._key_to_cluster.get(k)
            if cid:
                review_touch[cid] += 1
    rows = []
    for c in result.clusters:
        if c.type not in ORG_TYPES or len(c.member_keys) < 2:
            continue
        rs: set[str] = set()
        for mk in c.member_keys:
            rs |= roles.get(mk, set())
        rows.append(
            {
                "id": str(c.id),
                "type": c.type.value,
                "members": len(c.member_keys),
                "labels": len(c.aliases),
                "roles": sorted(rs),
                "review_pairs": review_touch.get(c.id, 0),
                "link_tier": c.link_tier,
                "sample_labels": list(c.aliases[:8]),
            }
        )
    rows.sort(key=lambda r: (-r["labels"], -r["review_pairs"], r["id"]))
    return rows[:n]


def sample_merged(result: ResolutionResult, roles: dict[str, set[str]], k: int, seed: int) -> list[dict]:
    """Seeded sample of org clusters merged across >1 distinct normalised label or source role."""
    pool = []
    for c in result.clusters:
        if c.type in ORG_TYPES and len(c.aliases) > 1 and not c.anchor_id:
            rs: set[str] = set()
            for mk in c.member_keys:
                rs |= roles.get(mk, set())
            pool.append((c, rs))
    pool.sort(key=lambda t: str(t[0].id))
    cross = [t for t in pool if len(t[1]) >= 2]
    rng = random.Random(seed)
    pick = rng.sample(cross, min(k, len(cross))) if cross else []
    return [
        {"id": str(c.id), "stable_key": c.stable_key, "link_tier": c.link_tier, "roles": sorted(rs), "labels": list(c.aliases[:10])}
        for c, rs in pick
    ]


def sample_suppliers(result: ResolutionResult, roles: dict[str, set[str]], k: int, seed: int) -> list[dict]:
    """Seeded sample of merged clusters made only of procurement suppliers (firm-name merges)."""
    pool = []
    for c in sorted(result.clusters, key=lambda c: str(c.id)):
        if c.type in ORG_TYPES and len(c.aliases) > 1 and not c.anchor_id:
            rs: set[str] = set()
            for mk in c.member_keys:
                rs |= roles.get(mk, set())
            if rs == {"procurement_supplier"}:
                pool.append(c)
    pick = random.Random(seed).sample(pool, min(k, len(pool)))
    return [{"id": str(c.id), "labels": list(c.aliases[:10])} for c in pick]


def run(name: str, ledger: ObservationLedger, *, improved: bool, zefix: bool, out: Path, seed: int, k: int) -> dict:
    t0 = time.time()
    stats: dict = {"mode": name}
    if improved:
        from sl_resolution.person_anchor import anchor_label_only_persons, apply_person_anchors

        directory = build_directory(ledger)
        anchors = anchor_label_only_persons(ledger, directory)
        stats["person_anchoring"] = {
            "label_only_subject_labels": len(anchors.observations_by_label),
            "label_only_subject_observations": sum(anchors.observations_by_label.values()),
            "labels_anchored": len(anchors.anchors),
            "observations_anchored": anchors.observations_anchored(),
            "labels_unresolved": len(anchors.unresolved),
            "observations_unresolved": anchors.observations_unresolved(),
            "unresolved_by_reason": anchors.reasons(),
            "anchored_detail": [
                {"label": a.label, "person_number": a.person_number, "evidence": a.evidence}
                for a in anchors.anchors.values()
            ],
            "directory_person_numbers_with_a_name": len(directory.names),
            "directory_person_numbers_with_seat_history": len(directory.seats),
        }
        ledger = apply_person_anchors(ledger, anchors.anchors, source_id="internet_archive")
    index = None
    if improved and zefix:
        recs = [
            ZefixRecord(uid=r["uid"], name=r["name"], aliases=tuple(r.get("aliases", ())))
            for r in _load(REPO / "data" / "zefix_uids.json")
        ]
        index = InMemoryZefixIndex(recs)
    # baseline passes no options so this script also runs against the pre-change resolver
    resolver = (
        EntityResolver(body_match=True, stable_ids=True, org_index=index) if improved else EntityResolver()
    )
    result = resolver.resolve(ledger)
    roles = org_roles(ledger)
    stats["persons"] = person_stats(ledger, result)
    stats["orgs"] = org_stats(ledger, result, roles)
    stats["clusters_total"] = len(result.clusters)
    stats["review_queue"] = len(result.review_queue)
    stats["link_tiers"] = link_tier_stats(result, roles)
    stats["top20_merged_org_clusters"] = top_ambiguous(result, roles)
    stats["clusters_with_alt_ids"] = sum(1 for c in result.clusters if getattr(c, "alt_ids", ()))
    stats["seconds"] = round(time.time() - t0, 1)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False))
    (out / f"cross_source_links_{name}.json").write_text(
        json.dumps(cross_source_links(result, roles), indent=2, ensure_ascii=False)
    )
    if improved:
        (out / "samples.json").write_text(
            json.dumps(sample_merged(result, roles, k, seed), indent=2, ensure_ascii=False)
        )
        (out / "samples_suppliers.json").write_text(
            json.dumps(sample_suppliers(result, roles, 20, seed), indent=2, ensure_ascii=False)
        )
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger", type=Path, default=ROOT / "build" / "ledger.json")
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "resolution")
    ap.add_argument("--mode", choices=("baseline", "improved", "both"), default="both")
    ap.add_argument("--no-zefix", action="store_true", help="skip the offline UID index")
    ap.add_argument("--sample", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261201)
    args = ap.parse_args(argv)

    ledger = load_ledger(args.ledger)
    modes = ("baseline", "improved") if args.mode == "both" else (args.mode,)
    for m in modes:
        s = run(m, ledger, improved=m == "improved", zefix=not args.no_zefix, out=args.out, seed=args.seed, k=args.sample)
        print(m, json.dumps({k: v for k, v in s.items() if k != "top20_merged_org_clusters"}, ensure_ascii=False)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
