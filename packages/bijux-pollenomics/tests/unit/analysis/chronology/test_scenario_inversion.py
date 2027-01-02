"""Complete chronology realizations, source axes and probability accounting."""

from collections.abc import Callable
from fractions import Fraction as Q
from typing import Any, cast

import pytest

from bijux_pollenomics.analysis.chronology.scenario_inversion import (
    ChronologyScenario,
    CountSample,
    compare_chronology_orders,
)

SAMPLES = (CountSample("a", "site", (0, 1)), CountSample("b", "site", (1, 0)))
STATES = (
    ChronologyScenario("first", Q(1, 2), (("a", "target"), ("b", "other"))),
    ChronologyScenario("second", Q(1, 2), (("a", "other"), ("b", "target"))),
)


def compare(
    samples: tuple[CountSample, ...] = SAMPLES,
    states: tuple[ChronologyScenario, ...] = STATES,
    inverse: Callable[[tuple[float, ...]], tuple[float, ...]] = lambda x: (x[0] ** 2,),
) -> dict[str, Any]:
    return cast(
        dict[str, Any],
        compare_chronology_orders(
            samples,
            states,
            taxon_axis=("x", "y"),
            source="site",
            window="target",
            inverse=inverse,
        ),
    )


def test_nonlinear_scenario_order_and_exact_input_mean() -> None:
    result = compare()
    assert result["status"] == "computed"
    assert result["mean_input"] == (Q(1, 2), Q(1, 2))
    assert result["inverse_of_mean"] == (0.25,)
    assert result["mean_of_inverses"] == (0.5,)
    assert result["state_denominators"] == (("first", 1), ("second", 1))
    assert compare(states=tuple(reversed(STATES))) == result


def test_affine_map_and_separate_within_window_pooling() -> None:
    affine = compare(inverse=lambda x: (2 * x[0] + 3,))
    assert affine["inverse_of_mean"] == affine["mean_of_inverses"] == (4.0,)
    # The same equality is a different estimand when the two inputs are
    # subwindows of one chronology rather than alternative realizations.
    subwindow_values = (0.0, 1.0)
    assert (2 * sum(subwindow_values) / 2 + 3) == sum(
        2 * x + 3 for x in subwindow_values
    ) / 2
    assert (sum(subwindow_values) / 2) ** 2 == 0.25
    assert sum(x**2 for x in subwindow_values) / 2 == 0.5


def test_missing_scenario_keeps_probability_and_never_renormalizes() -> None:
    empty = ChronologyScenario("second", Q(1, 2), (("a", "other"), ("b", "other")))
    result = compare(states=(STATES[0], empty))
    assert result["status"] == "unavailable"
    assert result["refused_probability"] == Q(1, 2)
    assert result["probability_policy"] == "no_conditional_renormalization"
    assert result["refused"] == [
        {"scenario": "second", "probability": Q(1, 2), "reason": "no_target_samples"}
    ]
    assert len(result["scenario_outcomes"]) == 1


def test_failed_inverse_keeps_the_scenario_mass() -> None:
    def inverse(x: tuple[float, ...]) -> tuple[float, ...]:
        if x[0] == 1:
            raise ValueError("outside declared model domain")
        return (0.0,)

    result = compare(inverse=inverse)
    assert result["status"] == "unavailable"
    assert result["refused_probability"] == Q(1, 2)
    assert result["refused"][0]["reason"] == "inverse_refused"


def test_source_axis_and_assignment_refusals() -> None:
    with pytest.raises(ValueError, match="ownership"):
        compare(samples=(SAMPLES[0], CountSample("b", "foreign", (1, 0))))
    with pytest.raises(ValueError, match="exactly once"):
        compare(states=(ChronologyScenario("only", Q(1), (("a", "target"),)),))
    with pytest.raises(ValueError, match="normalized"):
        compare(states=(ChronologyScenario("only", Q(1, 2), STATES[0].assignments),))
    with pytest.raises(ValueError, match="output dimensions"):
        compare(inverse=lambda x: (1.0,) if x[0] == 0 else (1.0, 2.0))
