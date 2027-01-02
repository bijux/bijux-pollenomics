from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.composition.mixture_fibers import (
    local_fraction_bounds,
    normalized_source,
    regional_cover_bounds,
)


def test_source_projective_rays_and_zero_deposition() -> None:
    identical = ((F(1), F(1)), (F(1), F(1)))
    assert normalized_source(identical, (F(1), F(2))) == (F(1, 2), F(1, 2))
    assert normalized_source(identical, (F(2), F(1))) == (F(1, 2), F(1, 2))
    identity = ((F(1), F(0)), (F(0), F(1)))
    assert normalized_source(identity, (F(1), F(2))) == (F(1, 3), F(2, 3))
    assert normalized_source(identity, (F(2), F(1))) == (F(2, 3), F(1, 3))
    scaled = ((F(2), F(0)), (F(0), F(1)))
    assert normalized_source(scaled, (F(1, 2), F(2))) == normalized_source(
        identity, (F(1), F(2))
    )
    with pytest.raises(ValueError, match="positive total"):
        normalized_source(identity, (F(0), F(0)))
    with pytest.raises(ValueError, match="aligned"):
        normalized_source(((F(1),),), (F(1), F(1)))


def test_joint_fraction_family_attainment_and_unresolved() -> None:
    known = ((F(1, 2), F(1), F(0)), (F(1, 4), F(1), F(0)))
    assert local_fraction_bounds(F(1, 2), known, F(1, 2)) == (F(1, 2), F(1, 2), True)
    ambiguous = ((F(0), F(1, 2), F(1, 2)), (F(1), F(1, 2), F(1, 2)))
    assert local_fraction_bounds(F(1, 2), ambiguous, F(1, 2)) == (F(0), F(1), False)
    assert local_fraction_bounds(F(3, 4), ambiguous, F(1, 2)) is None
    with pytest.raises(ValueError):
        local_fraction_bounds(F(1, 2), (), F(1, 2))
    with pytest.raises(ValueError):
        local_fraction_bounds(F(1, 2), ((F(0), F(-1), F(0)),), F(1, 2))


def test_fixed_source_weights_can_leave_regional_composition_ambiguous() -> None:
    states = ((F(1, 2), F(0), F(1)), (F(1, 2), F(1), F(0)), (F(1, 2), F(1, 2), F(1, 2)))
    assert regional_cover_bounds(F(1, 2), states) == (F(0), F(1))
    assert regional_cover_bounds(F(1, 2), (states[2],)) == (F(1, 2), F(1, 2))
    assert regional_cover_bounds(F(3, 4), states) is None
