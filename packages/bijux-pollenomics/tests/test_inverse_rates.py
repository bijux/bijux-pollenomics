from dataclasses import replace
from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_rates.finite_tikhonov import (
    SpectralCase,
    evaluate,
    verify,
)


def make_case(qualification: str = "half") -> SpectralCase:
    return SpectralCase(
        singular_values=(F(1), F(1, 2), F(0)),
        source=(F(1, 2), F(1, 2), F(0)),
        noise=(F(0), F(1, 4), F(0)),
        source_radius=F(1),
        noise_radius=F(1, 4),
        alpha=F(1, 4),
        qualification=qualification,
    )


@pytest.mark.parametrize("qualification", ["half", "one"])
def test_exact_spectral_contract(qualification: str) -> None:
    case = make_case(qualification)
    result = evaluate(case)
    assert verify(case, result)
    assert result.estimate[2] == result.signal[2] == 0
    assert result.error_squared <= result.upper_bound_squared
    assert not verify(case, replace(result, error_squared=result.error_squared + 1))
    assert not verify(case, replace(result, observation=(F(0),)))


@pytest.mark.parametrize(
    "change",
    [
        {"alpha": F(0)},
        {"noise_radius": F(0)},
        {"source_radius": F(1, 2)},
        {"singular_values": (F(2), F(1, 2), F(0))},
        {"noise": (F(0),)},
        {"alpha": 0.25},
        {"qualification": "two"},
    ],
)
def test_invalid_experiment_is_rejected(change: dict) -> None:
    case = replace(make_case(), **change)
    with pytest.raises(ValueError):
        evaluate(case)
    assert not verify(case, evaluate(make_case()))


def test_positive_synthetic_fields_have_indistinguishable_data() -> None:
    sigma, amplitude, epsilon = F(1, 4), F(1, 4), F(1, 16)
    assert sigma * amplitude == epsilon
    assert sigma * amplitude - epsilon == sigma * -amplitude + epsilon == 0
    assert 2 * amplitude**2 <= F(1, 4)  # sqrt(2) * amplitude <= 1/2
    assert 2 * amplitude == F(1, 2)


def test_exact_one_mode_minimax_solution_at_zero_observation() -> None:
    # The whole admissible interval remains possible at this observation.
    radius, sigma, epsilon = F(1, 4), F(1, 4), F(1, 16)
    possible = (-radius, radius)
    assert all(abs(sigma * value) <= epsilon for value in possible)
    # Zero attains radius, while any competing estimate has worst loss >= radius.
    assert max(abs(value) for value in possible) == radius
    for candidate in (F(-1), F(-1, 4), F(0), F(1, 4), F(1)):
        assert max(abs(candidate - value) for value in possible) >= radius
