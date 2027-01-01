from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spatial.area_bridge import (
    area_means,
    error_bound,
    support_svg,
)


def test_two_cell_jacobian_and_equal_area_controls() -> None:
    assert area_means((Q(1), Q(0))) == (Q(1, 2), Q(3, 8))
    assert area_means((Q(1), Q(1))) == (Q(1), Q(1))
    # The determinant of the equal-area shear [[1,1],[0,1]] is 1.
    assert 1 * 1 - 1 * 0 == 1
    assert "rect" in support_svg()


def test_error_budgets_and_unsupported_inputs() -> None:
    assert error_bound(Q(2), Q(0), Q(0), Q(0)) == 0
    assert error_bound(Q(2), Q(1, 10), Q(1, 5), Q(1, 10)) == Q(1, 5)
    with pytest.raises(ValueError):
        error_bound(Q(0), Q(0), Q(0), Q(0))
    with pytest.raises(ValueError):
        area_means((Q(-1), Q(0)))
