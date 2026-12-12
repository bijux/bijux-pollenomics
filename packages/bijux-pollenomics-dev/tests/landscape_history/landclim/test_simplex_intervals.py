"""Declared-interval simplex feasibility and endpoint tests."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.simplex_intervals import (
    Interval,
    project_group,
)


def test_closed_bounds_include_complement_constraints() -> None:
    values = {"a": Interval(F(1, 10), F(7, 10)), "b": Interval(F(4, 10), F(8, 10))}
    assert project_group(values, ["a"], F(1)) == Interval(F(2, 10), F(6, 10))
    assert project_group(values, [], F(1)) == Interval(F(0), F(0))
    assert project_group(values, ["a", "b"], F(1)) == Interval(F(1), F(1))
    assert project_group({"a": Interval(F(0), F(1, 4))}, ["a"], F(1)) is None


def test_open_endpoints_and_exact_ties_are_not_invented() -> None:
    values = {
        "a": Interval(F(0), F(1), lower_closed=False),
        "b": Interval(F(0), F(1), upper_closed=False),
    }
    assert project_group(values, ["a"], F(1)) == Interval(F(0), F(1), False, True)
    at_upper = {"a": Interval(F(1, 2), F(1), upper_closed=False)}
    assert project_group(at_upper, ["a"], F(1)) is None
    at_lower = {"a": Interval(F(1), F(1)), "b": Interval(F(0), F(1), False, True)}
    assert project_group(at_lower, ["a"], F(1)) is None


def test_hypothetical_nearest_even_tie_uses_declared_endpoint_flags() -> None:
    """A tie belongs to the even bin under this declared synthetic rule."""
    tie = F(5, 2)
    even_bin = {"a": Interval(F(3, 2), tie, True, True)}
    odd_bin = {"a": Interval(tie, F(7, 2), False, False)}
    assert project_group(even_bin, ["a"], tie) == Interval(tie, tie)
    assert project_group(odd_bin, ["a"], tie) is None


def test_invalid_intervals_and_axes_are_refused() -> None:
    valid = {"a": Interval(F(0), F(1))}
    for group in (["missing"], ["a", "a"]):
        with pytest.raises(ValueError, match="identities"):
            project_group(valid, group, F(1))
    for interval in (Interval(F(1, 2), F(1, 2), False, True), Interval(F(-1), F(0))):
        with pytest.raises(ValueError, match="nonempty and bounded"):
            project_group({"a": interval}, ["a"], F(1))
    with pytest.raises(ValueError, match="positive exact"):
        project_group(valid, ["a"], F(0))
