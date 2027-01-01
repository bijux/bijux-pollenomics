"""Exact controls for normalized-response identification."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.response.normalized import (
    linear_certificate,
    response,
)


def test_noninjective_and_injective_response_controls() -> None:
    assert response(F(1, 4), "fold") == response(F(3, 4), "fold") == (F(1, 2), F(1, 2))
    assert response(F(1, 4), "square") == (F(1, 10), F(9, 10))
    assert response(F(3, 4), "square") == (F(9, 10), F(1, 10))
    assert response(F(0), "square") == (F(0), F(1))
    with pytest.raises(ValueError):
        response(F(0), "fold")
    with pytest.raises(ValueError):
        response(F(-1), "square")


def test_strong_monotonicity_quadratic_identity() -> None:
    for a in range(-3, 4):
        for b in range(-3, 4):
            lhs, norm = linear_certificate((F(a), F(b)))
            assert lhs - norm == (a + b) ** 2
            assert lhs >= norm


def test_common_normalizer_floors_and_zero_probability() -> None:
    from bijux_pollenomics.analysis.lra.inverse_certificates.response.normalized import (
        affine_inverse,
    )

    assert affine_inverse((F(1, 2), F(1, 2)), (F(1), F(1)), (F(1, 4), F(1, 4))) == (
        F(1, 2),
        F(1, 2),
    )
    assert affine_inverse((F(0), F(1)), (F(1), F(1)), (F(1, 4), F(0))) is None
    assert affine_inverse((F(0), F(1)), (F(1), F(1)), (F(0), F(0))) == (F(0), F(1))
    with pytest.raises(ValueError):
        affine_inverse((F(1, 2), F(1, 2)), (F(0), F(1)), (F(0), F(0)))
