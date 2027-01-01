"""Exact synthetic controls for conditional mixture moment enclosures."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixture_moments import (
    Component,
    Interval,
    Mixture,
    enclose_joint_states,
    enclose_moments,
)


def exact(value: F) -> Interval:
    return Interval(value, value)


def point(value: F) -> Component:
    return Component(exact(value), exact(value * value), True)


def test_nonlinear_two_chronology_mixture() -> None:
    # T is 0 or 2 with equal probability; q(T)=T², so q(E[T])=1.
    result = enclose_moments(Mixture((F(1, 2), F(1, 2)), (point(F(0)), point(F(4)))))
    assert result.mean == exact(F(2))
    assert result.variance == exact(F(4))
    assert result.mean.lower != (F(1) ** 2)


def test_component_integration_error_is_separate_from_joint_alternatives() -> None:
    # T uniform on [0,1], q(T)=T²: E[q]=1/3 and E[q²]=1/5.
    bounded = Component(
        Interval(F(333, 1000), F(334, 1000)), Interval(F(199, 1000), F(201, 1000)), True
    )
    states = (
        Mixture((F(1, 2), F(1, 2)), (bounded, point(F(1)))),
        Mixture((F(3, 4), F(1, 4)), (point(F(0)), point(F(4)))),
    )
    first, second = enclose_joint_states(states)
    assert first.mean.lower <= F(2, 3) <= first.mean.upper
    assert first.variance.lower <= F(7, 45) <= first.variance.upper
    assert second.mean == exact(F(1))
    assert second.variance == exact(F(3))


def test_squared_mean_interval_crossing_zero_and_wide_error() -> None:
    state = Mixture(
        (F(1),), (Component(Interval(F(-1), F(2)), Interval(F(0), F(5)), True),)
    )
    assert enclose_moments(state).variance == Interval(F(0), F(5))


@pytest.mark.parametrize("weights", [(F(1, 3), F(1, 3)), (F(-1), F(2)), (0.5, 0.5)])
def test_invalid_or_uncertain_weights_are_not_silently_normalized(
    weights: tuple[object, ...],
) -> None:
    with pytest.raises(ValueError, match="weights"):
        Mixture(weights, (point(F(0)), point(F(1))))  # type: ignore[arg-type]


def test_missing_tail_bounds_and_inconsistent_moments_are_refused() -> None:
    with pytest.raises(ValueError, match="tail"):
        Component(exact(F(1)), exact(F(1)), False)
    with pytest.raises(ValueError, match="inconsistent"):
        Component(exact(F(2)), exact(F(3)), True)
    with pytest.raises(ValueError, match="jointly admitted"):
        enclose_joint_states(())
