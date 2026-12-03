"""Clustering primitives: union-find and the confidence bands that gate merges.

Pairs that score above ``auto_merge`` are merged automatically. Pairs in the
``[review_low, auto_merge)`` band are *not* merged — they go to a human review queue. Below
``review_low`` the mentions stay separate. No irreversible merge ever happens in the review
band without adjudication (ADR 0003).
"""

from __future__ import annotations

from dataclasses import dataclass, field


class UnionFind:
    def __init__(self, n: int) -> None:
        self._parent = list(range(n))
        self._rank = [0] * n

    def find(self, x: int) -> int:
        root = x
        while self._parent[root] != root:
            root = self._parent[root]
        while self._parent[x] != root:  # path compression
            self._parent[x], x = root, self._parent[x]
        return root

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self._rank[ra] < self._rank[rb]:
            ra, rb = rb, ra
        self._parent[rb] = ra
        if self._rank[ra] == self._rank[rb]:
            self._rank[ra] += 1

    def groups(self) -> dict[int, list[int]]:
        out: dict[int, list[int]] = {}
        for i in range(len(self._parent)):
            out.setdefault(self.find(i), []).append(i)
        return out


@dataclass(frozen=True)
class ConfidenceBands:
    auto_merge: float = 0.95
    review_low: float = 0.50


@dataclass(frozen=True)
class ReviewItem:
    """A candidate merge awaiting human adjudication. Reversible by construction: nothing is
    merged until a reviewer decides."""

    left: str
    right: str
    probability: float
    weight: float
    contributions: dict[str, tuple[int, float]] = field(default_factory=dict)

    @property
    def reason(self) -> str:
        top = sorted(self.contributions.items(), key=lambda kv: kv[1][1], reverse=True)
        detail = ", ".join(f"{name}(w={w:.1f})" for name, (_lvl, w) in top[:3])
        return f"p={self.probability:.2f}; {detail}"
