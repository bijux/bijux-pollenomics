"""Check the admitted shared Gaussian covariance of positive PPE laws."""

from fractions import Fraction
from math import log
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.uncertainty.lognormal_moments import (
    qualify_lognormal_moments,
)

AXIS = ("Betula", "Ulmus")


def test_deterministic_axis_retains_exact_zero() -> None:
    result = qualify_lognormal_moments(
        AXIS, np.array([2.0, 3.0]), AXIS, np.diag([0.0, 0.25])
    )
    assert result.axis == AXIS
    assert result.covariance_status == "exact_nonnegative_diagonal"
    assert result.minimum_log_argument == 1
    assert result.mean[0] == pytest.approx(log(2))
    np.testing.assert_array_equal(result.covariance[0], np.zeros(2))
    assert result.covariance[1, 1] == pytest.approx(log(37 / 36))


@pytest.mark.parametrize("covariance", [0.5, 1.0, -0.25])
def test_valid_coupled_block_preserves_shared_dependence(covariance: float) -> None:
    result = qualify_lognormal_moments(
        AXIS,
        np.ones(2),
        AXIS,
        np.array([[1.0, covariance], [covariance, 1.0]]),
    )
    assert result.covariance_status == "coupled_active_block_certified"
    assert result.covariance[0, 1] == pytest.approx(log(1 + covariance))
    assert result.covariance[0, 1] == result.covariance[1, 0]
    eigenvalues = np.linalg.eigvalsh(result.covariance)
    if covariance == 1.0:
        assert eigenvalues.min() == 0.0
    else:
        assert eigenvalues.min() > 0.0


def test_one_ulp_asymmetric_log_backend_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    log1p = np.log1p

    def asymmetric(values: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
        transformed: np.ndarray[Any, Any] = log1p(values)
        transformed[0, 1] = np.nextafter(transformed[0, 1], np.inf)
        return transformed

    monkeypatch.setattr(np, "log1p", asymmetric)
    with pytest.raises(
        ValidationError, match="Gaussian covariance must be exactly symmetric"
    ):
        qualify_lognormal_moments(
            AXIS, np.ones(2), AXIS, np.array([[1.0, 0.5], [0.5, 1.0]])
        )


def test_reject_psd_ppe_with_indefinite_positive_argument_transform() -> None:
    covariance = np.array([[1.0, -0.75], [-0.75, 1.0]])
    assert np.linalg.eigvalsh(covariance).min() > 0
    assert Fraction(1) + Fraction(-3, 4) == Fraction(1, 4)
    assert log(2) - log(4) == pytest.approx(-log(2))
    with pytest.raises(ValidationError, match="Gaussian covariance"):
        qualify_lognormal_moments(AXIS, np.ones(2), AXIS, covariance)


def test_log_domain_refuses_before_numerical_evaluation() -> None:
    covariance = np.array([[4.0, -1.0], [-1.0, 4.0]])
    assert np.linalg.eigvalsh(covariance).min() > 0
    with (
        np.errstate(all="raise"),
        pytest.raises(ValidationError, match="positive log arguments"),
    ):
        qualify_lognormal_moments(AXIS, np.ones(2), AXIS, covariance)


@pytest.mark.parametrize(
    ("means", "covariance_axis", "covariance", "message"),
    [
        (np.ones(2), AXIS[::-1], np.eye(2), "taxon axes differ"),
        (np.ones(2), AXIS, np.ones(2), "labelled axes"),
        (np.array([0.0, 1.0]), AXIS, np.eye(2), "finite and positive"),
        (np.array([np.inf, 1.0]), AXIS, np.eye(2), "finite and positive"),
        (np.array([True, True]), AXIS, np.eye(2), "binary64"),
        (np.ones(2), AXIS, np.array([[1.0, 0.1], [0.0, 1.0]]), "exactly symmetric"),
        (np.ones(2), AXIS, np.diag([-0.01, 1.0]), "PPE covariance"),
        (np.ones(2), AXIS, np.array([[0.0, 0.1], [0.1, 1.0]]), "PPE covariance"),
        (np.ones(2), AXIS, np.array([[1.0, np.inf], [np.inf, 1.0]]), "PPE covariance"),
        (np.array([1e150, 1e150]), AXIS, np.diag([1e-100, 1.0]), "lost support"),
    ],
)
def test_incompatible_source_moments_refuse(
    means: np.ndarray[Any, Any],
    covariance_axis: tuple[str, ...],
    covariance: np.ndarray[Any, Any],
    message: str,
) -> None:
    with pytest.raises(ValidationError, match=message):
        qualify_lognormal_moments(AXIS, means, covariance_axis, covariance)
