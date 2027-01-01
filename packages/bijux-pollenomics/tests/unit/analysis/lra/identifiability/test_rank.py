"""Exact rank certificates distinguish unrestricted and bounded fibers."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.identifiability.rank import identified, rank


def test_polynomial_regimes_and_feasible_witnesses() -> None:
    target = (F(0), F(1))
    for lam in (F(-2), F(1, 2), F(1)):
        assert identified(((F(1), F(0)), (F(0), lam)), target)
    singular = ((F(1), F(0)), (F(0), F(0)))
    assert not identified(singular, target)
    x, other = (F(1, 2), F(0)), (F(1, 2), F(1))
    assert all(
        sum((a * b for a, b in zip(row, x, strict=True)), F())
        == sum((a * b for a, b in zip(row, other, strict=True)), F())
        for row in singular
    )
    assert x[1] != other[1]
    assert not identified(((F(1), F(0)), (F(2), F(0))), target)
    assert identified(singular, (F(1), F(0)))
    assert identified(((F(0), F(1)),), target)
    assert not identified(((F(1), F(1)),), target)


def test_active_bounds_and_invalid_shapes() -> None:
    # On [0,1]^2 the only point with x1+x2=0 is (0,0), even though
    # the target is not identified on unrestricted fibers.
    assert not identified(((F(1), F(1)),), (F(1), F(0)))
    assert rank((), 2) == 0
    with pytest.raises(ValueError, match="rectangular"):
        rank(((F(1),),), 2)
