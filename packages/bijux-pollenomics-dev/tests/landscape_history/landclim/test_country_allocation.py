"""Test sharp allocation endpoints and shared category support."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.country_allocation import (
    bounds,
    extremal_witness,
    group_witness,
    validate_joint,
)


def test_sharp_margins_cover_zero_full_and_partial_subset() -> None:
    assert bounds(F(2, 5), F(7, 10)) == (F(1, 10), F(2, 5))
    assert bounds(F(2, 5), F(0)) == (F(0), F(0))
    assert bounds(F(2, 5), F(1)) == (F(2, 5), F(2, 5))
    for endpoint in bounds(F(2, 5), F(7, 10)):
        validate_joint([F(2, 5)], F(7, 10), [endpoint])
    assert extremal_witness([F(2, 5)], F(7, 10), 0, maximum=False) == (F(1, 10),)
    assert extremal_witness([F(2, 5)], F(7, 10), 0, maximum=True) == (F(2, 5),)
    with pytest.raises(ValueError, match="unit interval"):
        bounds(F(6, 5), F(1, 2))


def test_joint_categories_cannot_both_take_incompatible_maxima() -> None:
    shares = [F(1, 2), F(1, 2)]
    assert bounds(shares[0], F(1, 2))[1] == F(1, 2)
    with pytest.raises(ValueError, match="shared subset"):
        validate_joint(shares, F(1, 2), [F(1, 2), F(1, 2)])
    validate_joint(shares, F(1, 2), [F(1, 4), F(1, 4)])
    assert extremal_witness(shares, F(1, 2), 0, maximum=True) == (F(1, 2), F(0))
    assert extremal_witness(shares, F(1, 2), 0, maximum=False) == (F(0), F(1, 2))
    with pytest.raises(ValueError, match="whole-cell"):
        validate_joint([F(3, 4), F(3, 4)], F(1, 2), [F(1, 2), F(0)])


def test_exact_finite_simplex_has_attaining_witnesses() -> None:
    for a in range(5):
        for b in range(5 - a):
            shares = [F(a, 4), F(b, 4)]
            for support in range(5):
                fraction = F(support, 4)
                for target in range(2):
                    for maximum in (False, True):
                        witness = extremal_witness(
                            shares, fraction, target, maximum=maximum
                        )
                        assert (
                            witness[target]
                            == bounds(shares[target], fraction)[int(maximum)]
                        )
                        validate_joint(shares, fraction, witness)
                        grouped = group_witness(
                            shares, fraction, [0, 1], maximum=maximum
                        )
                        assert (
                            sum(grouped, F())
                            == bounds(sum(shares, F()), fraction)[int(maximum)]
                        )
                        validate_joint(shares, fraction, grouped)
