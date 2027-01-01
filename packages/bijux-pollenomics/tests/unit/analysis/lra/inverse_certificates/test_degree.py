from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.degree import polynomial_degree


def test_nonzero_degree_does_not_imply_unique_root() -> None:
    result = polynomial_degree("cubic")
    assert (result.degree, result.roots) == (1, 3)
    for x in (-1, 0, 1):
        assert x**3 - x == 0
    assert [3 * x**2 - 1 for x in (-1, 0, 1)] == [2, -1, 2]


def test_zero_degree_can_have_two_one_or_no_roots() -> None:
    assert polynomial_degree("quadratic", Q(1)).roots == 2
    assert polynomial_degree("quadratic", Q(1)).degree == 0
    assert polynomial_degree("quadratic", Q(0)).roots == 1
    assert polynomial_degree("quadratic", Q(-1)).roots == 0
    assert polynomial_degree("quadratic", Q(5)).roots == 0


def test_boundary_and_invalid_family_are_refused() -> None:
    with pytest.raises(ValueError, match="boundary"):
        polynomial_degree("quadratic", Q(4))
    with pytest.raises(ValueError):
        polynomial_degree("cubic", Q(1))
    with pytest.raises(ValueError):
        polynomial_degree("quadratic", 1)  # type: ignore[arg-type]
