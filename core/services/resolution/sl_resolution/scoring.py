"""Fellegi–Sunter probabilistic matching with explainable per-field weights.

For each comparison we assign the pair a *level* (e.g. names exact / close / weak / different)
and look up that level's m-probability (P(level | same entity)) and u-probability
(P(level | different entities)). The log2 Bayes factor log2(m/u) is the field's contribution
to the total match weight; summed with the prior it yields a match probability.

Every score carries its per-field contributions, so any merge decision is fully explainable
(the explainability mandate). The m/u priors below are sensible starting values to be
calibrated against a labelled sample; this is the same model Splink fits at scale, and a
Splink backend can replace this scorer behind the same interface.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Comparison:
    """One field comparison with (m, u) probabilities per level."""

    name: str
    level_fn: Callable[[dict[str, str], dict[str, str]], int]
    levels: tuple[tuple[float, float], ...]  # index = level → (m, u)

    def evaluate(self, a: dict[str, str], b: dict[str, str]) -> tuple[int, float]:
        # Pick the agreement level, then convert its (m, u) into a log2 Bayes factor: how much more
        # likely this level is for a true match (m) than a non-match (u). Positive → evidence for
        # same entity, negative → against. Degenerate m=0/u=0 are clamped to ±20 bits.
        level = self.level_fn(a, b)
        m, u = self.levels[level]
        weight = math.log2(m / u) if m > 0 and u > 0 else (-20.0 if m == 0 else 20.0)
        return level, weight


@dataclass(frozen=True)
class MatchScore:
    weight: float  # total log2 match weight (incl. prior)
    probability: float  # in (0, 1)
    contributions: dict[str, tuple[int, float]]  # field → (level, weight)


class FellegiSunterScorer:
    def __init__(self, comparisons: list[Comparison], prior: float = 1e-4) -> None:
        self._comparisons = comparisons
        self._prior_weight = math.log2(prior / (1 - prior))

    def score(self, a: dict[str, str], b: dict[str, str]) -> MatchScore:
        # Total match weight = prior log-odds + each field's Bayes factor (independence assumption).
        total = self._prior_weight
        parts: dict[str, tuple[int, float]] = {}
        for cmp in self._comparisons:
            level, weight = cmp.evaluate(a, b)
            parts[cmp.name] = (level, weight)
            total += weight
        # Logistic transform of the log2-odds back to a probability (guard against overflow).
        prob = 2.0**total / (1.0 + 2.0**total) if total < 50 else 1.0
        return MatchScore(weight=total, probability=prob, contributions=parts)


# --- concrete scorers ---
from sl_resolution.text import jaro_winkler  # noqa: E402


def _jw_level(field: str, thresholds: tuple[float, float, float]) -> Callable[..., int]:
    hi, mid, lo = thresholds

    def fn(a: dict[str, str], b: dict[str, str]) -> int:
        va, vb = a.get(field, ""), b.get(field, "")
        if not va or not vb:
            return 0
        s = jaro_winkler(va, vb)
        if s >= hi:
            return 3
        if s >= mid:
            return 2
        if s >= lo:
            return 1
        return 0

    return fn


def _equal_level(field: str) -> Callable[..., int]:
    def fn(a: dict[str, str], b: dict[str, str]) -> int:
        va, vb = a.get(field, ""), b.get(field, "")
        if not va or not vb:
            return 0  # missing → neutral level
        return 1 if va == vb else 0

    return fn


def _three_level(field: str) -> Callable[..., int]:
    """0 = either value missing (neutral), 1 = both present but differ (negative evidence),
    2 = both present and equal (positive evidence). Distinguishing 'differ' from 'missing' is
    what lets a mismatched birth year / canton actively *separate* homonyms."""

    def fn(a: dict[str, str], b: dict[str, str]) -> int:
        va, vb = a.get(field, ""), b.get(field, "")
        if not va or not vb:
            return 0
        return 2 if va == vb else 1

    return fn


def build_person_scorer() -> FellegiSunterScorer:
    return FellegiSunterScorer(
        comparisons=[
            Comparison(
                "full_name",
                _jw_level("full_norm", (0.95, 0.88, 0.80)),
                levels=((0.02, 0.90), (0.06, 0.06), (0.12, 0.03), (0.80, 0.01)),
            ),
            Comparison(
                "surname_phonetic",
                _equal_level("surname_phon"),
                levels=((0.10, 0.97), (0.90, 0.03)),
            ),
            Comparison(
                "birth_year",
                _three_level("birth_year"),
                # missing → neutral; differ → near-decisive negative; equal → strong positive.
                levels=((0.50, 0.50), (0.01, 0.70), (0.95, 0.02)),
            ),
            Comparison(
                "canton",
                _three_level("canton"),
                # canton can legitimately differ (people move / data lags) → moderate, not decisive.
                levels=((0.45, 0.45), (0.12, 0.55), (0.60, 0.05)),
            ),
        ],
        # Prior reflects the match rate *within a blocking partition* (same surname phonetic),
        # not across the whole cross-product — blocking already removes most non-matches.
        prior=0.01,
    )


def build_org_scorer() -> FellegiSunterScorer:
    return FellegiSunterScorer(
        comparisons=[
            Comparison(
                "org_name",
                _jw_level("name_norm", (0.97, 0.90, 0.82)),
                levels=((0.02, 0.92), (0.05, 0.05), (0.13, 0.02), (0.80, 0.01)),
            ),
            Comparison(
                "name_phonetic",
                _equal_level("name_phon"),
                levels=((0.20, 0.90), (0.80, 0.10)),
            ),
        ],
        prior=0.02,
    )
