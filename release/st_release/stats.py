"""Exact binomial confidence intervals, scipy-free.

Clopper-Pearson: lower bound L solves P(X >= k | p=L) = alpha/2, upper bound U solves
P(X <= k | p=U) = alpha/2. Solved by bisection on the exact binomial tail (log-space terms), which
is monotone in p, so it converges to machine precision.
"""

from __future__ import annotations

import math


def _log_pmf(i: int, n: int, p: float) -> float:
    if p <= 0.0:
        return 0.0 if i == 0 else -math.inf
    if p >= 1.0:
        return 0.0 if i == n else -math.inf
    return (
        math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
        + i * math.log(p) + (n - i) * math.log1p(-p)
    )


def binom_cdf(k: int, n: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p)."""
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    return min(1.0, sum(math.exp(_log_pmf(i, n, p)) for i in range(k + 1)))


def binom_sf_ge(k: int, n: int, p: float) -> float:
    """P(X >= k)."""
    if k <= 0:
        return 1.0
    return min(1.0, sum(math.exp(_log_pmf(i, n, p)) for i in range(k, n + 1)))


def clopper_pearson(k: int, n: int, confidence: float = 0.95) -> tuple[float, float]:
    """Two-sided exact interval for a binomial proportion k/n."""
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= k <= n:
        raise ValueError("need 0 <= k <= n")
    a = (1.0 - confidence) / 2.0
    if k == 0:
        lo = 0.0
    else:  # P(X >= k | p) increases in p
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if binom_sf_ge(k, n, mid) < a:
                lo = mid
            else:
                hi = mid
        lo = (lo + hi) / 2
    if k == n:
        up = 1.0
    else:  # P(X <= k | p) decreases in p
        l2, h2 = 0.0, 1.0
        for _ in range(200):
            mid = (l2 + h2) / 2
            if binom_cdf(k, n, mid) > a:
                l2 = mid
            else:
                h2 = mid
        up = (l2 + h2) / 2
    return lo, up
