"""Check front ambiguity while varying all listed nuisance states."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.front_identifiability import (
    Front,
    ambiguous_front_pairs,
)


def test_visible_indistinguishable_and_nuisance_fronts() -> None:
    latitudes = (F(0), F(1), F(2))
    identity = ((F(1), F(0), F(0)), (F(0), F(1), F(0)), (F(0), F(0), F(1)))
    a = Front("a", F(0), F(0), F(1, 2))
    b = Front("b", F(1), F(0), F(1, 2))
    assert ambiguous_front_pairs(latitudes, identity, (a, b), F(0)) == ()
    assert ambiguous_front_pairs(latitudes, ((F(1), F(0), F(0)),), (a, b), F(0)) == (
        ("a", "b"),
    )
    zero = Front("zero", F(1), F(1, 2), F(0))
    assert ambiguous_front_pairs(latitudes, ((F(1), F(0), F(0)),), (a, zero), F(0)) == (
        ("a", "zero"),
    )
    assert ambiguous_front_pairs(latitudes, identity, (a, b), F(1, 4)) == (("a", "b"),)


def test_invalid_receiver_is_refused() -> None:
    with pytest.raises(ValueError, match="unit weights"):
        ambiguous_front_pairs(
            (F(0),), ((F(0),),), (Front("a", F(0), F(0), F(0)),), F(0)
        )
