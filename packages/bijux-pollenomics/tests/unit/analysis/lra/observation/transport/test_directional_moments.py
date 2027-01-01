"""Exact directional alias and constrained-field observations."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.transport.directional_moments import (
    feasible_first_moments,
    linear_identification,
    observations,
)


def test_symmetric_orientations_alias_distinct_nonnegative_fields() -> None:
    fields = ((F(1, 2), F(0)), (F(0), F(1, 4)))
    coarse = ("0", "pi")
    measured = observations(*fields[0], coarse)
    assert measured == observations(*fields[1], coarse)
    assert measured == (F(13, 12), F(11, 12))
    assert not linear_identification(coarse)
    assert feasible_first_moments(fields, coarse, measured) == (F(0), F(1, 4))
    extended = ("0", "pi", "pi/3")
    assert linear_identification(extended)
    assert observations(*fields[0], extended) != observations(*fields[1], extended)
    assert feasible_first_moments(
        fields, extended, observations(*fields[0], extended)
    ) == (F(1, 4),)


def test_invalid_fields_and_incompatible_observations() -> None:
    with pytest.raises(ValueError, match="coefficients"):
        observations(F(1), F(1), ("0",))
    with pytest.raises(ValueError, match="receiver"):
        linear_identification(("0", "0"))
    assert feasible_first_moments(((F(0), F(0)),), ("0",), (F(2),)) == ()
