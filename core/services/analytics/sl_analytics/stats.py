"""Shared statistical primitives so every structural metric ships with honest uncertainty.

A point estimate alone ("centrality = 12", "concentration = 0.4") is not defensible. These helpers
attach confidence intervals (bootstrap), significance (permutation tests — no distributional
assumptions), and multiple-comparison control (Benjamini–Hochberg) for when we rank many entities.
All deterministic via an explicit seed, so results are reproducible (ADR 0001).
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass


def mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


@dataclass(frozen=True)
class Estimate:
    """A point estimate with a (1-alpha) confidence interval."""

    point: float
    low: float
    high: float
    n: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "point": round(self.point, 4),
            "ci_low": round(self.low, 4),
            "ci_high": round(self.high, 4),
            "n": self.n,
        }


def bootstrap_ci(
    values: Sequence[float],
    *,
    statistic: Callable[[Sequence[float]], float] = mean,
    iterations: int = 1000,
    alpha: float = 0.05,
    seed: int = 0,
) -> Estimate:
    """Percentile bootstrap CI for ``statistic`` over ``values``."""
    n = len(values)
    if n == 0:
        return Estimate(0.0, 0.0, 0.0, 0)
    point = statistic(values)
    if n == 1:
        return Estimate(point, point, point, 1)
    rng = random.Random(seed)  # noqa: S311 — resampling, not cryptographic
    # Resample with replacement `iterations` times and recompute the statistic each time, building
    # its sampling distribution; the CI is then the empirical alpha/2 and 1-alpha/2 percentiles.
    stats = sorted(
        statistic([values[rng.randrange(n)] for _ in range(n)]) for _ in range(iterations)
    )
    lo = stats[max(0, int((alpha / 2) * iterations))]
    hi = stats[min(iterations - 1, int((1 - alpha / 2) * iterations))]
    return Estimate(point, lo, hi, n)


def two_group_permutation(
    a: Sequence[float], b: Sequence[float], *, iterations: int = 2000, seed: int = 0
) -> float:
    """Two-sided permutation p-value for a difference in means between two groups."""
    if not a or not b:
        return 1.0
    observed = abs(mean(a) - mean(b))
    pool = list(a) + list(b)
    na = len(a)
    rng = random.Random(seed)  # noqa: S311
    count = 0
    for _ in range(iterations):
        rng.shuffle(pool)
        if abs(mean(pool[:na]) - mean(pool[na:])) >= observed - 1e-12:
            count += 1
    return (count + 1) / (iterations + 1)


def pearson_r(x: Sequence[float], y: Sequence[float]) -> float:
    """Pearson correlation. With a 0/1 ``x`` this is the point-biserial correlation."""
    n = len(x)
    if n < 2 or len(y) != n:
        return 0.0
    mx, my = mean(x), mean(y)
    sxy = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y, strict=True))
    sxx = sum((xi - mx) ** 2 for xi in x)
    syy = sum((yi - my) ** 2 for yi in y)
    denom = (sxx * syy) ** 0.5
    return sxy / denom if denom > 0 else 0.0


def correlation_permutation(
    x: Sequence[float], y: Sequence[float], *, iterations: int = 2000, seed: int = 0
) -> tuple[float, float]:
    """(Pearson r, two-sided permutation p-value) — shuffles y against x."""
    r = pearson_r(x, y)
    observed = abs(r)
    yy = list(y)
    rng = random.Random(seed)  # noqa: S311
    count = 0
    for _ in range(iterations):
        rng.shuffle(yy)
        if abs(pearson_r(x, yy)) >= observed - 1e-12:
            count += 1
    return r, (count + 1) / (iterations + 1)


def benjamini_hochberg(pvalues: Sequence[float]) -> list[float]:
    """Benjamini–Hochberg adjusted q-values (FDR control) for a set of p-values."""
    m = len(pvalues)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvalues[i])  # indices, smallest p first
    q = [0.0] * m
    # Walk from the largest p (rank m) down to the smallest, keeping a running minimum of
    # p*m/rank. The running min enforces BH's required monotonicity (q-values never increase as
    # p decreases) in a single pass. `order[rank-1]` maps a rank back to its original position.
    running_min = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        running_min = min(running_min, pvalues[idx] * m / rank)
        q[idx] = round(min(1.0, running_min), 6)
    return q
