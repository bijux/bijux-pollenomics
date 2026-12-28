"""Shared admission of finite covariance matrices in correlation units."""

from __future__ import annotations

import numpy as np

from .errors import ValidationError


def narrow_binary64_covariance(raw: np.ndarray) -> np.ndarray:
    """Refuse a nonzero covariance entry that would be interpreted as zero."""
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        narrowed = np.asarray(raw, dtype=np.float64)
    if np.any((raw != 0) & (narrowed == 0)):
        raise ValidationError("PPE covariance precision lost at binary64 admission")
    return narrowed


def covariance_validation_error(covariance: np.ndarray) -> str | None:
    """Check dimensionless symmetry and PSD, refusing lost nonzero correlations."""
    if not np.isfinite(covariance).all():
        return "finite and symmetric"
    variance = np.diag(covariance)
    if (
        np.any(variance < 0)
        or np.any(covariance[variance == 0] != 0)
        or np.any(covariance[:, variance == 0] != 0)
    ):
        return "positive semidefinite"
    supported = variance > 0
    if not supported.any():
        return None
    retained = covariance[np.ix_(supported, supported)]
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        sd = np.sqrt(variance[supported])
        denominators = sd[:, None] * sd[None, :]
        correlation = retained / denominators
    if (
        not np.isfinite(correlation).all()
        or np.any((retained != 0) & (correlation == 0))
        or np.any(denominators == 0)
        or not np.isfinite(denominators).all()
    ):
        return "positive semidefinite"
    # Every covariance correlation must lie within the unit interval. This
    # also bounds the later symmetry and eigensolver arithmetic.
    if np.any(np.abs(correlation) > 1 + 1e-12):
        return "positive semidefinite"
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        if not np.allclose(correlation, correlation.T, rtol=0, atol=1e-12):
            return "finite and symmetric"
        if np.linalg.eigvalsh(correlation).min() < -1e-12:
            return "positive semidefinite"
    return None
