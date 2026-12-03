"""Statistical significance for structural signals via a degree-preserving null model.

A raw count ("12 parliamentarians share boards") is meaningless without a baseline: how many
co-mandate pairs would we expect by chance, holding each person's mandate count and each
organisation's size fixed? We answer with a configuration-model Monte Carlo (double-edge swaps on
the person↔organisation bipartite graph) and report a z-score + empirical p-value. This keeps the
"descriptive only" promise honest — we report structure relative to chance, never intent.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from sl_analytics.metrics import ReadableGraph, _person_org_mandates


@dataclass(frozen=True)
class Significance:
    observed: int
    null_mean: float
    null_std: float
    z_score: float
    p_value: float
    iterations: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "observed": self.observed,
            "null_mean": round(self.null_mean, 2),
            "null_std": round(self.null_std, 2),
            "z_score": round(self.z_score, 2),
            "p_value": round(self.p_value, 4),
            "iterations": self.iterations,
        }


def _co_mandate_pairs(person_orgs: dict[int, set[int]]) -> int:
    """Number of distinct person-pairs sharing ≥1 organisation."""
    org_members: dict[int, list[int]] = {}
    for person, orgs in person_orgs.items():
        for o in orgs:
            org_members.setdefault(o, []).append(person)
    pairs: set[tuple[int, int]] = set()
    for members in org_members.values():
        members.sort()
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                pairs.add((members[i], members[j]))
    return len(pairs)


def _randomize(
    edges: list[tuple[int, int]], rng: random.Random, swaps: int
) -> list[tuple[int, int]]:
    """Double-edge swap: preserves both person-degree and org-degree (configuration model)."""
    e = list(edges)
    edge_set = set(e)
    n = len(e)
    if n < 2:
        return e
    for _ in range(swaps):
        i, j = rng.randrange(n), rng.randrange(n)
        if i == j:
            continue
        (p1, o1), (p2, o2) = e[i], e[j]
        if o1 == o2 or p1 == p2:
            continue
        if (p1, o2) in edge_set or (p2, o1) in edge_set:
            continue
        edge_set.discard((p1, o1))
        edge_set.discard((p2, o2))
        edge_set.add((p1, o2))
        edge_set.add((p2, o1))
        e[i], e[j] = (p1, o2), (p2, o1)
    return e


def interlock_significance(
    graph: ReadableGraph, *, iterations: int = 100, seed: int = 0
) -> Significance:
    """Significance of the observed person↔person co-mandate count vs a degree-preserving null."""
    person_orgs, _ = _person_org_mandates(graph)
    # Map UUIDs to ints for fast swapping.
    pidx = {p: i for i, p in enumerate(person_orgs)}
    edges: list[tuple[int, int]] = []
    oidx: dict[object, int] = {}
    for p, orgs in person_orgs.items():
        for o in orgs:
            edges.append((pidx[p], oidx.setdefault(o, len(oidx))))

    observed = _co_mandate_pairs(
        {pidx[p]: {oidx[o] for o in orgs} for p, orgs in person_orgs.items()}
    )

    rng = random.Random(seed)  # noqa: S311 — Monte Carlo sampling, not cryptographic
    swaps = max(10 * len(edges), 100)
    samples: list[int] = []
    for _ in range(iterations):
        rand_edges = _randomize(edges, rng, swaps)
        po: dict[int, set[int]] = {}
        for p, o in rand_edges:
            po.setdefault(p, set()).add(o)
        samples.append(_co_mandate_pairs(po))

    mean = sum(samples) / len(samples) if samples else 0.0
    var = sum((s - mean) ** 2 for s in samples) / len(samples) if samples else 0.0
    std = var**0.5
    z = (observed - mean) / std if std > 0 else 0.0
    p = sum(1 for s in samples if s >= observed) / len(samples) if samples else 1.0
    return Significance(
        observed=observed,
        null_mean=mean,
        null_std=std,
        z_score=z,
        p_value=p,
        iterations=iterations,
    )
