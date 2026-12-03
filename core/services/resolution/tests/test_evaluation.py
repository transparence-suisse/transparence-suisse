from pathlib import Path

from sl_resolution import calibrate_threshold, evaluate, load_gold_pairs, normalize_org

GOLD = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "resolution" / "gold_pairs.json"


class TestPlaceStripping:
    def test_trailing_city_is_removed(self) -> None:
        assert normalize_org("Movendo, Bern") == normalize_org("Movendo")
        assert normalize_org("Union syndicale suisse, Berne") == normalize_org(
            "Union syndicale suisse"
        )

    def test_non_place_comma_segment_is_kept(self) -> None:
        # A comma segment that is NOT a known place must not be stripped (precision).
        assert normalize_org("Müller, Meier & Co") != normalize_org("Müller")


class TestGoldEvaluation:
    def test_gold_loads(self) -> None:
        pairs = load_gold_pairs(GOLD)
        assert len(pairs) >= 12
        assert {p.kind for p in pairs} == {"person", "org"}

    def test_org_resolution_is_strong(self) -> None:
        orgs = [p for p in load_gold_pairs(GOLD) if p.kind == "org"]
        m = evaluate(orgs, threshold=0.9)
        # Place-stripping + legal-form normalisation should make org matching near-perfect here.
        assert m.precision >= 0.9
        assert m.recall >= 0.9

    def test_calibration_finds_reasonable_threshold(self) -> None:
        pairs = load_gold_pairs(GOLD)
        t, m = calibrate_threshold(pairs)
        assert 0.5 <= t <= 0.99
        assert m.f1 >= 0.8  # the matcher is genuinely good on the gold set

    def test_no_false_merges_at_calibrated_threshold(self) -> None:
        pairs = load_gold_pairs(GOLD)
        _, m = calibrate_threshold(pairs)
        # Precision matters most for a transparency tool: avoid wrongly merging distinct entities.
        assert m.precision >= 0.85
