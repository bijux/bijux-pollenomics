"""Exact conditional controls for simplex pairwise covariance."""

from fractions import Fraction as F
from itertools import product

from bijux_pollenomics_dev.essd_reproduction.pft_covariance.lengths import (
    LengthInterval,
    assess_laminar_uncertainty,
)


def moments(rows: tuple[tuple[F, F, F], ...]) -> tuple[F, F, F]:
    assert sum((w for w, _, _ in rows), F()) == 1
    assert all(w >= 0 and x >= 0 and y >= 0 and x + y <= 1 for w, x, y in rows)
    a = sum((w * x for w, x, _ in rows), F())
    b = sum((w * y for w, _, y in rows), F())
    xy = sum((w * x * y for w, x, y in rows), F())
    return a, b, xy - a * b


def test_attaining_laws_and_all_intermediate_values() -> None:
    for a, b in product((F(0), F(1, 5), F(1, 2), F(1)), repeat=2):
        s = a + b
        if not 0 < s <= 1:
            continue
        lower = ((a, F(1), F(0)), (b, F(0), F(1)), (1 - s, F(0), F(0)))
        upper = ((s, a / s, b / s), (1 - s, F(0), F(0)))
        assert moments(lower) == (a, b, -a * b)
        assert moments(upper) == (a, b, a * b * (1 - s) / s)
        for fraction in (F(0), F(1, 3), F(1)):
            combined = tuple((fraction * w, x, y) for w, x, y in lower) + tuple(
                ((1 - fraction) * w, x, y) for w, x, y in upper
            )
            expected = fraction * (-a * b) + (1 - fraction) * a * b * (1 - s) / s
            assert moments(combined) == (a, b, expected)


def test_gram_length_feasibility_does_not_imply_simplex_covariance() -> None:
    def fixed(x: F) -> LengthInterval:
        return LengthInterval(x, x)

    result = assess_laminar_uncertainty(
        {"x": fixed(F(3, 10)), "y": fixed(F(3, 10)), "sum": fixed(F(3, 5))},
        {"sum": ("x", "y")},
    )
    assert result.feasible
    a = b = F(1, 5)
    implied_covariance = F(9, 100)
    assert implied_covariance > a * b * (1 - a - b) / (a + b) == F(3, 50)
    assert F(9, 100) <= a * (1 - a)
