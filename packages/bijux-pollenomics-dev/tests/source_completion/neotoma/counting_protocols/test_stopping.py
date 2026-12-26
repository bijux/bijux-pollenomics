"""Control stopping rules against independently enumerable examples."""

from fractions import Fraction
import math

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.counting_protocols.stopping import (
    compare_stopping_rules,
)


def test_binary_control_exposes_stopping_bias() -> None:
    fixed, area, adaptive = compare_stopping_rules(0.5, 2, 2)
    assert fixed["detection"] == 0.75
    assert fixed["mean_fraction"] == 0.5
    # First draw target: 1/2 at 1; first miss then target: 1/4 at 1/2;
    # two misses: 1/4 at zero.
    assert adaptive["mean_fraction"] == float(Fraction(5, 8))
    assert adaptive["bias"] == float(Fraction(1, 8))
    assert adaptive["standard_deviation"] == pytest.approx(math.sqrt(11 / 64))
    assert adaptive["expected_count"] == 1.5
    assert area["detection"] == pytest.approx((1 - math.exp(-1)) / (1 - math.exp(-2)))
    assert area["undefined_probability"] == pytest.approx(math.exp(-2))
    assert area["expected_count"] == pytest.approx(2 / (1 - math.exp(-2)))
    assert area["expected_count_unconditional"] == 2


def test_rare_target_and_boundary_populations() -> None:
    fixed, _, adaptive = compare_stopping_rules(0.01, 100, 100)
    assert fixed["detection"] == pytest.approx(1 - 0.99**100)
    assert adaptive["detection"] == pytest.approx(fixed["detection"])
    assert adaptive["bias"] > 0
    tiny, _, _ = compare_stopping_rules(1e-9, 1, 1)
    assert tiny["detection"] == pytest.approx(1e-9, rel=1e-14)
    _, tiny_area, _ = compare_stopping_rules(0.01, 2, 1e-6)
    assert tiny_area["expected_count"] == pytest.approx(1.0000005, rel=1e-12)
    assert tiny_area["expected_count_unconditional"] == 1e-6
    for p in (0.0, 1.0):
        results = compare_stopping_rules(p, 3, 2)
        for result in results:
            assert result["mean_fraction"] == pytest.approx(p)
            assert result["standard_deviation"] == pytest.approx(0)


def test_invalid_model_inputs_refuse() -> None:
    invalid = [
        (float("nan"), 1, 1),
        (0.1, 0, 1),
        (0.1, 2, 0),
        (True, 2, 1),
        (0.1, True, 1),
        (1e-15, 2, 1),
    ]
    for args in invalid:
        with pytest.raises(ValueError):
            compare_stopping_rules(*args)
