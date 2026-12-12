"""Sharp hypothetical completions under the declared linear quantile rule."""

from fractions import Fraction
from itertools import product
from typing import cast

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.composition import (
    LoveCoverDrawError,
    condition_love_cover,
)
from bijux_pollenomics_lra.reconstruction.inputs import _summary_frames


def _type7(values: tuple[Fraction, ...], probability: Fraction) -> Fraction:
    if not values or not 0 <= probability <= 1:
        raise ValueError("A nonempty population and probability in [0,1] are required")
    ordered = sorted(values)
    position = probability * (len(ordered) - 1)
    index = position.numerator // position.denominator
    fraction = position - index
    return (
        ordered[index]
        if index == len(ordered) - 1
        else ordered[index] * (1 - fraction) + ordered[index + 1] * fraction
    )


def _completion_bounds(
    retained: tuple[Fraction, ...], statuses: tuple[str, ...], probability: Fraction
) -> tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]] | None:
    """Bound a declared hypothetical completion; no failed draw is imputed."""
    if not 0 <= probability <= 1:
        raise ValueError("Probability must be in [0,1]")
    if any(status not in {"valid", "zero_positive_mass"} for status in statuses):
        raise ValueError(
            "Unsupported or unresolved attempts do not define a completion"
        )
    if len(retained) != statuses.count("valid") or any(
        type(x) is not Fraction or not 0 <= x <= 1 for x in retained
    ):
        raise ValueError("Retained values must match valid bounded attempts")
    if not statuses:
        return None
    missing = len(statuses) - len(retained)
    low = retained + (Fraction(0),) * missing
    high = retained + (Fraction(1),) * missing
    return (
        (sum(low, Fraction()) / len(low), sum(high, Fraction()) / len(high)),
        (_type7(low, probability), _type7(high, probability)),
    )


def test_hypothetical_completion_matches_conditioned_summary_and_extrema() -> None:
    raw = np.array(
        [[[0.0, 1.0]], [[0.5, 0.5]], [[1.0, 0.0]], [[0.0, 0.0]], [[0.0, 0.0]]]
    )
    cover, status = condition_love_cover(raw, np.array([True]))
    statuses = tuple(status[:, 0])
    assert statuses == (
        "valid",
        "valid",
        "valid",
        "zero_positive_mass",
        "zero_positive_mass",
    )
    assert np.isnan(cover[3:]).all()
    retained = (Fraction(0), Fraction(1, 2), Fraction(1))
    original = _summary_frames(cover, np.array([1.0]), ["A", "B"], mean_na_rm=True)
    assert original["mean"].iloc[0, 0] == pytest.approx(0.5)
    assert original["Q10"].iloc[0, 0] == pytest.approx(0.1)
    assert original["Q90"].iloc[0, 0] == pytest.approx(0.9)
    assert np.isnan(
        cast(
            float,
            _summary_frames(cover, np.array([1.0]), ["A", "B"], mean_na_rm=False)[
                "mean"
            ].iloc[0, 0],
        )
    )
    for q, expected in (
        (Fraction(1, 10), (Fraction(0), Fraction(1, 5))),
        (Fraction(1, 2), (Fraction(0), Fraction(1))),
        (Fraction(9, 10), (Fraction(4, 5), Fraction(1))),
    ):
        bounds = _completion_bounds(retained, statuses, q)
        assert bounds == ((Fraction(3, 10), Fraction(7, 10)), expected)
        grid = (
            Fraction(0),
            Fraction(1, 4),
            Fraction(1, 2),
            Fraction(3, 4),
            Fraction(1),
        )
        outcomes = [
            _type7(retained + candidate, q) for candidate in product(grid, repeat=2)
        ]
        assert min(outcomes) == expected[0] and max(outcomes) == expected[1]
    # Both endpoint populations are valid two-taxon compositions.
    for filling, mean, q10, q90 in ((0.0, 0.3, 0.0, 0.8), (1.0, 0.7, 0.2, 1.0)):
        completed = np.concatenate(
            (cover[:3], np.array([[[filling, 1 - filling]], [[filling, 1 - filling]]]))
        )
        observed = _summary_frames(completed, np.array([1.0]), ["A", "B"])
        assert observed["mean"].iloc[0, 0] == pytest.approx(mean)
        assert observed["Q10"].iloc[0, 0] == pytest.approx(q10)
        assert observed["Q90"].iloc[0, 0] == pytest.approx(q90)


def test_zero_retained_and_unattempted_are_distinct() -> None:
    q = Fraction(1, 10)
    assert _completion_bounds((), (), q) is None
    assert _completion_bounds((), ("zero_positive_mass",), q) == (
        (Fraction(0), Fraction(1)),
        (Fraction(0), Fraction(1)),
    )
    with pytest.raises(LoveCoverDrawError) as caught:
        condition_love_cover(np.zeros((1, 1, 2)), np.array([True]))
    assert caught.value.draw_status.tolist() == [["zero_positive_mass"]]
    _, unsupported = condition_love_cover(np.zeros((1, 1, 2)), np.array([False]))
    assert unsupported.tolist() == [["unsupported"]]
    with pytest.raises(ValueError, match="Unsupported"):
        _completion_bounds((), tuple(unsupported[:, 0]), q)
    with pytest.raises(ValueError, match="Unsupported"):
        _completion_bounds((), ("resource_limit",), q)
    with pytest.raises(ValueError, match="Unsupported"):
        _completion_bounds((), ("nonfinite",), q)


def test_bad_inputs_and_declared_quantile_convention() -> None:
    with pytest.raises(ValueError, match="match valid"):
        _completion_bounds((Fraction(1, 2),), ("zero_positive_mass",), Fraction(1, 2))
    with pytest.raises(ValueError, match="match valid"):
        _completion_bounds((Fraction(3, 2),), ("valid",), Fraction(1, 2))
    with pytest.raises(ValueError, match="Probability"):
        _completion_bounds((Fraction(1, 2),), ("valid",), Fraction(2))
    assert _type7((Fraction(0), Fraction(1)), Fraction(1, 10)) == Fraction(1, 10)
    assert _type7((Fraction(1, 3),), Fraction(9, 10)) == Fraction(1, 3)
    two_draws = np.array([[[0.0]], [[1.0]]])
    assert _summary_frames(two_draws, np.array([1.0]), ["A"])["Q10"].iloc[
        0, 0
    ] == pytest.approx(0.1)
    assert np.quantile(two_draws, 0.1, method="nearest") == 0
    # Unknown nonfinite raw draws remain refused by the real conditioner.
    with pytest.raises(ValidationError):
        condition_love_cover(
            np.array([[[1.0, 0.0]], [[np.nan, 1.0]]]), np.array([True])
        )
