"""Entity-resolution evaluation: turn confidence numbers into measured precision/recall.

A labelled gold set of pairs (same / not-same) lets us score the matcher honestly and calibrate
the merge threshold to maximise F1, instead of hand-waving "confidence 0.98". Without this, every
downstream number is unfalsifiable.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sl_resolution.resolver import org_features, person_features
from sl_resolution.scoring import (
    FellegiSunterScorer,
    build_org_scorer,
    build_person_scorer,
)


@dataclass(frozen=True)
class LabeledPair:
    left: dict[str, str]
    right: dict[str, str]
    same: bool
    kind: str  # "person" | "org"
    note: str = ""


@dataclass(frozen=True)
class Metrics:
    tp: int
    fp: int
    fn: int
    tn: int
    threshold: float

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if (self.tp + self.fp) else 1.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if (self.tp + self.fn) else 1.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    @property
    def accuracy(self) -> float:
        total = self.tp + self.fp + self.fn + self.tn
        return (self.tp + self.tn) / total if total else 1.0

    def as_dict(self) -> dict[str, float | int]:
        return {
            "threshold": self.threshold,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1": round(self.f1, 4),
            "accuracy": round(self.accuracy, 4),
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "tn": self.tn,
        }


def _scorer_for(kind: str) -> FellegiSunterScorer:
    return build_person_scorer() if kind == "person" else build_org_scorer()


def evaluate(pairs: list[LabeledPair], *, threshold: float) -> Metrics:
    """Score the appropriate matcher over ``pairs`` at a decision ``threshold``."""
    tp = fp = fn = tn = 0
    for pair in pairs:
        prob = _scorer_for(pair.kind).score(pair.left, pair.right).probability
        predicted_same = prob >= threshold
        if predicted_same and pair.same:
            tp += 1
        elif predicted_same and not pair.same:
            fp += 1
        elif not predicted_same and pair.same:
            fn += 1
        else:
            tn += 1
    return Metrics(tp=tp, fp=fp, fn=fn, tn=tn, threshold=threshold)


def calibrate_threshold(
    pairs: list[LabeledPair], *, grid: list[float] | None = None
) -> tuple[float, Metrics]:
    """Return the (threshold, metrics) that maximises F1 over a grid (ties → higher precision)."""
    grid = grid or [i / 100 for i in range(50, 100)]
    best: tuple[float, Metrics] | None = None
    for t in grid:
        m = evaluate(pairs, threshold=t)
        if best is None or (m.f1, m.precision) > (best[1].f1, best[1].precision):
            best = (t, m)
    assert best is not None
    return best


def load_gold_pairs(path: Path) -> list[LabeledPair]:
    """Load a gold set. Each record gives raw names/attrs; features are built the same way the
    resolver builds them, so the eval measures the real pipeline."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    pairs: list[LabeledPair] = []
    for r in raw:
        kind = r["kind"]
        if kind == "person":
            left = person_features(
                r["left"], birth=r.get("left_birth", ""), canton=r.get("left_canton", "")
            )
            right = person_features(
                r["right"], birth=r.get("right_birth", ""), canton=r.get("right_canton", "")
            )
        else:
            left = org_features(r["left"])
            right = org_features(r["right"])
        pairs.append(
            LabeledPair(
                left=left, right=right, same=bool(r["same"]), kind=kind, note=r.get("note", "")
            )
        )
    return pairs
