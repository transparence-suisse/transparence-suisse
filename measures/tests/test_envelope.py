import pytest

from st_measures.envelope import ClaimTested, Measurement


def _m(**kw):
    base = dict(
        name="t", question="How concentrated are awards?", method="HHI per unit",
        coverage={"years": [2021]}, results={"x": 1}, base_rate={"median": 0.1},
        claims_tested=[ClaimTested("claim", "hypothesis", "inconclusive", "why")],
        caveats=["c"], sources=["bkb_procurement"], reproducibility="python -m st_measures.cli",
    )
    base.update(kw)
    return Measurement(**base)


def test_valid_measurement_writes(tmp_path):
    assert _m().write(tmp_path).exists()


def test_rule5_requires_claim():
    with pytest.raises(ValueError, match="rule 5"):
        _m(claims_tested=[]).validate()


def test_rejects_unknown_source():
    with pytest.raises(ValueError, match="unknown source"):
        _m(sources=["nope"]).validate()


def test_rejects_verdict_words():
    with pytest.raises(ValueError, match="verdict"):
        _m(caveats=["this looks suspicious"]).validate()
