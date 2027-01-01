"""Exercise complete and truncated observations on synthetic rational grids."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixing.operators import (
    circular_convolution,
    full_convolution,
    matching_factorizations,
    probability_kernel,
    segmented_observations,
    tracer_rank,
)


def test_complementary_tracers_identify_every_periodic_mode() -> None:
    first = (F(1), F(0), F(1), F(0))
    second = (F(1), F(1), F(0), F(0))
    assert tracer_rank((first,)) == 2
    assert tracer_rank((second,)) == 3
    assert tracer_rank((first, second)) == 4
    a = (F(1, 2), F(1, 2), F(0), F(0))
    b = (F(1, 2), F(0), F(1, 2), F(0))
    assert circular_convolution(first, a) != circular_convolution(first, b)


def test_common_zero_hides_distinct_normalized_kernels() -> None:
    tracer = (F(1), F(1))
    a, b = (F(1), F(0)), (F(0), F(1))
    assert tracer_rank((tracer,)) == 1
    assert circular_convolution(tracer, a) == circular_convolution(tracer, b)
    assert probability_kernel(a) != probability_kernel(b)


def test_complete_convolution_and_independent_factor_constraint() -> None:
    a, b = (F(1, 2), F(1, 2)), (F(1, 3), F(2, 3))
    response = (F(1, 6), F(1, 2), F(1, 3))
    assert full_convolution(a, b) == response
    alternatives = ((a, b), (b, a))
    assert matching_factorizations(response, alternatives) == (0, 1)
    admitted = tuple(pair for pair in alternatives if pair[0] == a)
    assert admitted == ((a, b),)
    assert matching_factorizations(response, admitted) == (0,)
    assert full_convolution(a, b)[:2] == full_convolution(b, a)[:2]


def test_truncation_can_hide_different_complete_operators() -> None:
    signal = (F(1),)
    a, b = (F(1, 2), F(1, 2), F(0)), (F(1, 2), F(0), F(1, 2))
    assert full_convolution(signal, a)[:1] == full_convolution(signal, b)[:1]
    assert full_convolution(signal, a) != full_convolution(signal, b)


def test_periodic_wrap_differs_from_zero_extended_boundary() -> None:
    signal, kernel = (F(0), F(1)), (F(1, 2), F(1, 2))
    assert circular_convolution(signal, kernel) == (F(1, 2), F(1, 2))
    assert full_convolution(signal, kernel)[:2] == (F(0), F(1, 2))


@pytest.mark.parametrize("bad", [(), (F(0), F(0)), (F(-1), F(2)), (0.5, 0.5)])
def test_invalid_kernel_is_rejected(bad: tuple[object, ...]) -> None:
    with pytest.raises(ValueError):
        probability_kernel(bad)  # type: ignore[arg-type]


def test_malformed_observation_and_empty_candidates_are_rejected() -> None:
    with pytest.raises(ValueError):
        circular_convolution((F(1),), (F(1), F(0)))
    with pytest.raises(ValueError):
        tracer_rank(((F(1),), (F(1), F(0))))
    with pytest.raises(ValueError):
        matching_factorizations((F(1),), ())


def test_hiatus_does_not_transfer_or_reveal_a_gap_history() -> None:
    segments = (0, None, 1, 1)
    kernel = (F(1, 2), F(1, 2))
    first = (F(1), F(0), F(0), F(1))
    second = (F(1), F(1), F(0), F(1))
    assert segmented_observations(first, kernel, segments) == (
        F(1, 2),
        None,
        F(0),
        F(1, 2),
    )
    assert segmented_observations(first, kernel, segments) == segmented_observations(
        second, kernel, segments
    )
    assert segmented_observations(first, (F(1),), segments) == (F(1), None, F(0), F(1))
    with pytest.raises(ValueError, match="cannot recur"):
        segmented_observations(first, kernel, (0, None, 0, 0))
