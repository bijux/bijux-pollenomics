"""Check probability-distance bounds without hiding source mass residuals."""

from math import fsum, nextafter

import pytest

from bijux_pollenomics.analysis.lra_validation import ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.metrics import (
    DistanceCompositionMassRefusal,
    hellinger_distance,
    score_pollen,
    score_vegetation,
)


def test_overunit_mass_is_refused_with_raw_mass_and_residual() -> None:
    left = {"a": 0.5, "b": 0.5000000008, "c": 0.0, "d": 0.0}
    right = {"a": 0.0, "b": 0.0, "c": 0.5, "d": 0.5000000008}
    before = (left.copy(), right.copy())
    for consumer in (score_vegetation, hellinger_distance):
        with pytest.raises(ValidationRefusal) as error:
            consumer(left, right)
        assert isinstance(error.value, DistanceCompositionMassRefusal)
        assert error.value.reason_code == "distance_composition_mass_above_one"
        assert error.value.raw_mass == fsum(left.values())
        assert error.value.mass_residual == fsum([*left.values(), -1.0])
    assert (left, right) == before
    with pytest.raises(ValidationRefusal, match="mass"):
        hellinger_distance(left, right, arithmetic_profile="source-compatible-22c6e480")


def test_exact_and_underunit_disjoint_support_and_identity() -> None:
    a = {"a": 0.5, "b": 0.5, "c": 0.0, "d": 0.0}
    b = {"a": 0.0, "b": 0.0, "c": 0.5, "d": 0.5}
    assert score_vegetation(a, b).total_variation == 1.0
    assert hellinger_distance(a, b) == pytest.approx(1.0, abs=1e-15)
    assert hellinger_distance(a, a) == 0.0
    assert score_vegetation(a, a).total_variation == 0.0
    near = {**a, "b": nextafter(0.5, 0.0)}
    assert 0 <= score_vegetation(near, b).total_variation <= 1
    assert 0 <= hellinger_distance(near, b) <= 1
    assert score_pollen(a, {"a": 1, "b": 1, "c": 0, "d": 0}).total_variation == 0


def test_disjoint_closed_panels_remain_bounded_under_summation_roundoff() -> None:
    p = [
        0.06259158929486941,
        0.1062651284681617,
        0.009541388426566207,
        0.1090079107422913,
        0.06433164572420767,
        0.23014234639208742,
        0.2150669564842576,
        0.1290276090975582,
        0.008190806322866362,
        0.06583461904713414,
    ]
    q = [
        0.05233472178236332,
        0.044923837818519094,
        0.04997642938295006,
        0.1877807254185827,
        0.030595112800706436,
        0.011070612796023964,
        0.20037350366079268,
        0.12206459985446326,
        0.21387610886545522,
        0.08700434762014331,
    ]
    assert fsum(p) == fsum(q) == 1.0
    left = {
        **{f"a{i:02}": x for i, x in enumerate(p)},
        **{f"b{i:02}": 0.0 for i in range(10)},
    }
    right = {
        **{f"a{i:02}": 0.0 for i in range(10)},
        **{f"b{i:02}": x for i, x in enumerate(q)},
    }
    assert score_vegetation(left, right).total_variation == 1.0
    assert 0 <= hellinger_distance(left, right) <= 1


def test_genuinely_unclosed_mass_remains_invalid() -> None:
    with pytest.raises(ValidationRefusal):
        score_vegetation({"a": 0.4, "b": 0.4}, {"a": 0.5, "b": 0.5})


def test_binary64_closure_roundoff_is_normalized_and_raw_residual_retained() -> None:
    left = {"a": 0.5, "b": nextafter(0.5, 1.0), "c": 0.0}
    right = {"a": 0.0, "b": 0.0, "c": 1.0}
    left["a"] = nextafter(0.5, 1.0)
    original = left.copy()
    residual = fsum([*left.values(), -1.0])
    score = score_vegetation(left, right)
    assert score.prediction_mass_residual == residual > 0
    assert score.observation_mass_residual == 0
    assert score.total_variation <= 1
    assert hellinger_distance(left, right) <= 1
    assert left == original
    pollen = score_pollen(left, {"a": 0, "b": 0, "c": 1})
    historical = score_pollen(left, {"a": 0, "b": 0, "c": 1}, preserve_binary64=True)
    assert (
        pollen.prediction_mass_residual
        == historical.prediction_mass_residual
        == residual
    )
    assert pollen.total_variation <= 1
    assert historical.total_variation <= 1
