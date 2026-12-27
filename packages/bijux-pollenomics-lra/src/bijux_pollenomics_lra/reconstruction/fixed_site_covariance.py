"""Fixed-site REVEALS delta covariance with full PPE dependence."""

from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

from bijux_pollenomics_lra.models.covariance import covariance_validation_error
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import _reject_masked_values
from bijux_pollenomics_lra.reconstruction.covariance_precision import (
    ppe_jacobian as checked_ppe_jacobian,
)
from bijux_pollenomics_lra.reconstruction.covariance_precision import (
    propagate_block,
    sum_blocks,
    validate_block,
)

PROFILE = "reveals-fixed-site-delta-covariance-v1"


@dataclass(frozen=True, slots=True)
class FixedSiteCovariance:
    """Conditional cover and separate counting/PPE covariance components."""

    cover: np.ndarray
    counting_covariance: np.ndarray
    ppe_covariance: np.ndarray
    total_covariance: np.ndarray
    standard_error: np.ndarray
    profile: str = PROFILE


def fixed_site_cover_covariance(
    counts: np.ndarray,
    deposition: np.ndarray,
    ppe: np.ndarray,
    ppe_covariance: np.ndarray,
    *,
    taxon_measured: np.ndarray,
) -> FixedSiteCovariance:
    """Propagate conditional multinomial counts and independent PPE uncertainty.

    For site s and taxon i, the unclosed weight is
    ``w_i = sum_s counts[s,i] / (deposition[s,i] * ppe[i])``. The delta method
    uses independent fixed-total multinomial counts at each site and the full
    covariance of the shared PPE vector. Sites and PPE are assumed independent.
    Each site's integer count total must be below 2**53 so its fixed
    multinomial denominator remains exactly representable in binary64.
    Every binary64 reciprocal deposition/PPE factor must remain finite and
    positive, including zero-count axes used by the covariance derivative.
    Positive corrected counts must remain positive after closure; a taxon
    cannot disappear solely through numerical underflow.
    Vanished nonzero count derivatives are retried with division first and
    refused if that evaluation cannot represent the derivative. Closure
    diagonals rounded to zero are recovered from other positive shares.
    Overflow of the parameter product refuses even when an alternate
    evaluation could represent its reciprocal.
    Site selection, chronology, geometry and transport uncertainty are held
    fixed; no site bootstrap or empirical vegetation accuracy is represented.
    Declared PPE variances must be nonnegative, with no covariance for a
    zero-variance taxon. Symmetry and positive-semidefinite checks use a
    dimensionless tolerance after scaling by marginal standard deviations,
    so changing common PPE units cannot admit an invalid covariance.
    Propagated components use the conditional computed-Jacobian precision
    policy in ``reconstruction.covariance_precision``, including separate
    input-asymmetry allowance and a midpoint-only PSD diagnostic. Near-zero
    cancellation does not establish the sign or exact source fidelity.
    """
    for value, name in (
        (counts, "counts"),
        (deposition, "deposition"),
        (ppe, "ppe"),
        (ppe_covariance, "ppe_covariance"),
        (taxon_measured, "taxon_measured"),
    ):
        _reject_masked_values(value, name)
    raw_counts = np.asarray(counts)
    if raw_counts.dtype.kind not in "iuf" or (
        raw_counts.dtype.kind in "iu"
        and np.any(np.abs(raw_counts.astype(object)) > 2**53 - 1)
    ):
        raise ValidationError("Fixed-site counts must be numeric, not coerced")
    for value in (deposition, ppe, ppe_covariance):
        if np.asarray(value).dtype.kind not in "iuf":
            raise ValidationError("Fixed-site parameters must be numeric, not coerced")
    n = np.asarray(raw_counts, dtype=float)
    measured = np.asarray(taxon_measured)
    if measured.dtype != bool or measured.shape != n.shape:
        raise ValidationError(
            "Measured-taxon mask must be boolean with site/taxon axes"
        )
    if not measured.all():
        raise ValidationError(
            "Unmeasured source taxa cannot be treated as observed zero counts",
            reason_code="taxon_measurement_unresolved",
        )
    k = np.asarray(deposition, dtype=float)
    p = np.asarray(ppe, dtype=float)
    cp = np.asarray(ppe_covariance, dtype=float)
    if (
        n.ndim != 2
        or n.shape[0] < 1
        or n.shape[1] < 2
        or k.shape != n.shape
        or p.shape != (n.shape[1],)
        or cp.shape != (n.shape[1], n.shape[1])
    ):
        raise ValidationError("Fixed-site REVEALS input axes are inconsistent")
    if (
        not np.isfinite(n).all()
        or np.any(n < 0)
        or np.any(n > 2**53 - 1)
        or np.any(n != np.floor(n))
        or np.any(n.sum(axis=1) >= 2**53)
        or np.any(n.sum(axis=1) <= 0)
        or not np.isfinite(k).all()
        or np.any(k <= 0)
        or not np.isfinite(p).all()
        or np.any(p <= 0)
        or not np.isfinite(cp).all()
    ):
        raise ValidationError("Invalid fixed-site counts, deposition or PPE covariance")

    if covariance_validation_error(cp) is not None:
        raise ValidationError("Invalid fixed-site PPE covariance")

    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        factors = 1 / (k * p[None, :])
    if not np.isfinite(factors).all() or np.any(factors <= 0):
        raise ValidationError(
            "Fixed-site correction factors are not finite and positive"
        )
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        weights = (n * factors).sum(axis=0)
        total = weights.sum()
    if not np.isfinite(total) or total <= 0:
        raise ValidationError("Fixed-site corrected total is invalid")
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        cover = weights / total
    if np.any((weights > 0) & (cover == 0)):
        raise ValidationError("Fixed-site positive cover is not representable")
    closure_jacobian = np.eye(len(p)) - cover[:, None]
    for axis in range(len(p)):
        if closure_jacobian[axis, axis] == 0:
            closure_jacobian[axis, axis] = math.fsum(
                float(cover[other]) for other in range(len(p)) if other != axis
            )
    counting_block = None
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        for site_counts, site_factors in zip(n, factors, strict=True):
            site_total = site_counts.sum()
            fraction = site_counts / site_total
            count_covariance = site_total * (
                np.diag(fraction) - np.outer(fraction, fraction)
            )
            jacobian = closure_jacobian * site_factors[None, :] / total
            vanished = (closure_jacobian != 0) & (jacobian == 0)
            if np.any(vanished):
                retried = closure_jacobian * (site_factors[None, :] / total)
                if np.any(~np.isfinite(retried[vanished])) or np.any(
                    retried[vanished] == 0
                ):
                    raise ValidationError(
                        "Fixed-site count derivative is not representable"
                    )
                jacobian[vanished] = retried[vanished]
            if not np.isfinite(jacobian).all():
                raise ValidationError("Fixed-site count derivatives are not finite")
            block = propagate_block(jacobian, count_covariance)
            counting_block = (
                sum_blocks((block,))
                if counting_block is None
                else sum_blocks((counting_block, block))
            )
    if counting_block is None:
        raise ValidationError("Fixed-site count covariance is unavailable")
    ppe_jacobian = checked_ppe_jacobian(closure_jacobian, cover, p)
    ppe_block = propagate_block(ppe_jacobian, cp)
    combined_block = sum_blocks((counting_block, ppe_block))
    for block in (counting_block, ppe_block, combined_block):
        validate_block(block)
    counting, ppe_part, combined = (
        counting_block.value,
        ppe_block.value,
        combined_block.value,
    )
    standard_error = np.sqrt(np.maximum(np.diag(combined), 0))
    for value in (cover, counting, ppe_part, combined, standard_error):
        value.setflags(write=False)
    return FixedSiteCovariance(cover, counting, ppe_part, combined, standard_error)
