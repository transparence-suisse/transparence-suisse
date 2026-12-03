from sl_analytics.stats import (
    benjamini_hochberg,
    bootstrap_ci,
    correlation_permutation,
    mean,
    pearson_r,
    two_group_permutation,
)


class TestBootstrap:
    def test_constant_has_zero_width(self) -> None:
        e = bootstrap_ci([5.0] * 20, seed=1)
        assert e.point == 5.0 and e.low == 5.0 and e.high == 5.0

    def test_point_inside_interval(self) -> None:
        e = bootstrap_ci([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], seed=1)
        assert e.low <= e.point <= e.high
        assert e.low < e.high

    def test_empty(self) -> None:
        assert bootstrap_ci([]).n == 0


class TestPermutation:
    def test_identical_groups_not_significant(self) -> None:
        p = two_group_permutation([1, 2, 3, 4], [1, 2, 3, 4], iterations=1000, seed=1)
        assert p > 0.2

    def test_separated_groups_significant(self) -> None:
        p = two_group_permutation(
            [10, 11, 12, 13, 14], [0, 1, 2, 3, 4], iterations=2000, seed=1
        )
        assert p < 0.05


class TestCorrelation:
    def test_perfect_positive(self) -> None:
        assert round(pearson_r([1, 2, 3, 4], [2, 4, 6, 8]), 6) == 1.0

    def test_perfect_negative(self) -> None:
        assert round(pearson_r([1, 2, 3, 4], [8, 6, 4, 2]), 6) == -1.0

    def test_point_biserial_with_binary(self) -> None:
        # binary affiliation vs continuous agreement
        r = pearson_r([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1])
        assert r > 0.9

    def test_strong_correlation_low_p(self) -> None:
        x = list(range(12))
        y = [v * 2 + (1 if v % 2 else -1) for v in x]
        r, p = correlation_permutation(x, y, iterations=2000, seed=1)
        assert r > 0.9 and p < 0.05


class TestBH:
    def test_monotonic_and_bounded(self) -> None:
        q = benjamini_hochberg([0.001, 0.01, 0.02, 0.5, 0.9])
        assert all(0 <= v <= 1 for v in q)
        assert q[0] <= q[-1]

    def test_empty(self) -> None:
        assert benjamini_hochberg([]) == []

    def test_mean_helper(self) -> None:
        assert mean([2, 4]) == 3.0
        assert mean([]) == 0.0
