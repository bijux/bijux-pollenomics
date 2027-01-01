"""Score projection and confounding in finite Gaussian controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.identifiability.information import (
    efficient_information,
    information_bound,
)


def test_gaussian_schur_complement_and_score_projection() -> None:
    # Y1=theta+eta+e1, Y2=eta+e2, independent N(0,1) errors.
    information = efficient_information(F(1), F(1), F(2))
    assert information == F(1, 2)
    assert information_bound(information) == 2
    # Efficient score e1 - (e1+e2)/2 is orthogonal to the nuisance score.
    assert F(1) - F(1, 2) * F(2) == 0


def test_confounding_and_invalid_information_refuse_bound() -> None:
    assert efficient_information(F(1), F(1), F(1)) == 0
    with pytest.raises(ValueError, match="strictly positive"):
        information_bound(F(0))
    with pytest.raises(ValueError, match="positive-semidefinite"):
        efficient_information(F(1), F(2), F(1))
    with pytest.raises(ValueError, match="positive-semidefinite"):
        efficient_information(F(1), F(0), F(0))
