"""Explicit shared site, count and PPE draws for multi-site REVEALS."""

from __future__ import annotations

from dataclasses import dataclass
from math import fsum

import numpy as np

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import _reject_masked_values
from bijux_pollenomics_lra.reconstruction.covariance import (
    exact_binary64_sample_covariance,
)

JOINT_COVARIANCE_EXACT_WORK_BUDGET = 500_000

PROFILE = "reveals-joint-site-count-ppe-draws-v1"


def _count_total(row: np.ndarray) -> int:
    """Sum admitted native integer-valued counts without dtype rounding."""
    total = sum(int(value) for value in row)
    if total >= 2**53:
        raise ValidationError("Joint REVEALS count totals are invalid")
    return total


@dataclass(frozen=True, slots=True)
class JointSiteDrawResult:
    """Closed rows and sample covariance on fixed geometry and chronology.

    ``covariance_status`` is ``exact_stored_binary64`` when covariance is
    rounded from the exact sample covariance of stored binary64 rows. It is
    ``floating_point_unverified`` when a work limit or extended dtype requires
    NumPy arithmetic; those values can have cancellation error or wrong signs.
    Neither status certifies input, closure arithmetic, or a sampling model.
    """

    cover_draws: np.ndarray
    mean_cover: np.ndarray
    covariance: np.ndarray
    standard_error: np.ndarray
    profile: str = PROFILE
    covariance_status: str = "floating_point_unverified"


def _closed_joint_draws(
    sampled_counts: np.ndarray,
    deposition: np.ndarray,
    ppe: np.ndarray,
) -> np.ndarray:
    """Preserve ordinary pooled arithmetic and cancel unresolved common scales."""
    calculation_dtype = np.result_type(
        sampled_counts.dtype, deposition.dtype, ppe.dtype, np.float64
    )
    sampled_counts = np.asarray(sampled_counts, dtype=calculation_dtype)
    deposition = np.asarray(deposition, dtype=calculation_dtype)
    ppe = np.asarray(ppe, dtype=calculation_dtype)
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        weights = (sampled_counts / deposition).sum(axis=1) / ppe
        totals = weights.sum(axis=1)
        closed = weights / totals[:, None]
        unresolved = (
            ~np.isfinite(weights).all(axis=1)
            | ~np.isfinite(totals)
            | (totals <= 0)
            | np.any(
                np.any(sampled_counts > 0, axis=1)
                & (weights < np.finfo(weights.dtype).tiny),
                axis=1,
            )
        )
        if np.any(unresolved):
            # A duplicated site retains the same count draw and geometry. Sum
            # its positive contributions before applying the shared PPE draw.
            closed = np.asarray(closed, dtype=calculation_dtype)
            corrected = np.log(
                np.asarray(sampled_counts[unresolved], dtype=calculation_dtype)
            ) - np.log(np.asarray(deposition[unresolved], dtype=calculation_dtype))
            logged = np.logaddexp.reduce(corrected, axis=1) - np.log(
                np.asarray(ppe[unresolved], dtype=calculation_dtype)
            )
            scaled = np.exp(logged - logged.max(axis=1, keepdims=True))
            closed[unresolved] = scaled / scaled.sum(axis=1, keepdims=True)
    tolerance = max(1e-12, np.finfo(closed.dtype).eps * closed.shape[1])
    if not np.isfinite(closed).all() or not np.allclose(
        closed.sum(axis=1), 1, rtol=0, atol=tolerance
    ):
        raise ValidationError("Joint REVEALS corrected draw is numerically unresolved")
    if np.any(np.any(sampled_counts > 0, axis=1) & (closed == 0)):
        raise ValidationError(
            "Joint REVEALS positive-count cover rounded to zero",
            reason_code="joint_draw_positive_support_unresolved",
        )
    return np.asarray(closed)


def _mean_closed_draws(closed: np.ndarray) -> np.ndarray:
    """Preserve constant columns and bound the mean by its stored closed draws."""
    accumulation_dtype = np.result_type(closed.dtype, np.float64)
    mean = np.mean(closed, axis=0, dtype=accumulation_dtype)
    minimum = closed.min(axis=0)
    maximum = closed.max(axis=0)
    constant = minimum == maximum
    mean[constant] = minimum[constant]
    tolerance = max(1e-12, np.finfo(closed.dtype).eps * closed.shape[1])

    def unresolved() -> bool:
        return bool(
            not np.isfinite(mean).all()
            or np.any(mean < minimum)
            or np.any(mean > maximum)
            or abs(mean.sum() - 1) > tolerance
        )

    if unresolved():
        if np.dtype(accumulation_dtype).itemsize <= np.dtype(np.float64).itemsize:
            mean = np.array(
                [
                    fsum(float(value) for value in column) / len(column)
                    for column in closed.T
                ],
                dtype=accumulation_dtype,
            )
        else:
            anchor = closed[0]
            mean = anchor + np.mean(closed - anchor, axis=0, dtype=accumulation_dtype)
        mean[constant] = minimum[constant]
    if unresolved():
        raise ValidationError("Joint REVEALS draw mean is numerically unresolved")
    return np.asarray(mean)


def joint_site_cover_draws(
    counts: np.ndarray,
    deposition: np.ndarray,
    site_indices: np.ndarray,
    count_draws: np.ndarray,
    ppe_draws: np.ndarray,
    *,
    taxon_measured: np.ndarray,
) -> JointSiteDrawResult:
    """Close supplied joint draws after correcting each sampled site's geometry.

    Each row of ``site_indices`` samples original site positions with replacement.
    Count draws are indexed by original site so a duplicated site uses the same
    count draw twice. One PPE vector is shared across all sites in a replicate.
    Nonnegative integral observed and supplied counts are summed as exact
    integers before each site's fixed total is compared; totals of 2**53 or
    more are refused. This checks totals, not zero-probability support or the
    sampling law that generated a draw.
    The producer of draws owns their stochastic model and provenance; this
    calculation neither infers a random seed nor treats site rows as independent
    when the same site was selected twice. If any positive-count taxon closes
    to zero in any replicate, the entire result is refused. Exact zero-count taxa
    remain valid. Mean accumulation uses at least binary64 precision, preserves
    constant stored columns exactly, and checks component hulls and closure;
    it does not renormalize the stored draws or certify their numerical accuracy.
    A positive draw mean or a variance of distinct draw values
    that rounds to zero is also refused; nonzero floating-point results do not
    certify their precision. Binary64 sample covariance is calculated exactly
    from stored closed draws within a bounded work budget, then rounded. Above
    that budget or for an extended dtype, NumPy covariance is returned with an
    explicit unverified status and can have cancellation error or wrong signs.
    Constant stored columns have exact zero covariance. An unresolved zero for
    varying columns or an unrepresentable exact covariance is refused. Numeric
    inputs reject explicit Boolean values;
    a Boolean already converted upstream to a number cannot be distinguished.
    """
    for value, name in (
        (counts, "counts"),
        (deposition, "deposition"),
        (site_indices, "site_indices"),
        (count_draws, "count_draws"),
        (ppe_draws, "ppe_draws"),
        (taxon_measured, "taxon_measured"),
    ):
        _reject_masked_values(value, name)
    for value, name in (
        (counts, "counts"),
        (deposition, "deposition"),
        (site_indices, "site_indices"),
        (count_draws, "count_draws"),
        (ppe_draws, "ppe_draws"),
    ):
        if isinstance(value, np.ndarray) and value.dtype.kind not in "Ob":
            continue
        try:
            original = np.asarray(value, dtype=object)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValidationError(f"{name} must be a numeric array") from error
        if any(isinstance(item, (bool, np.bool_)) for item in original.flat):
            raise ValidationError(f"{name} cannot contain Boolean values")
    raw = [
        np.asarray(value)
        for value in (counts, deposition, site_indices, count_draws, ppe_draws)
    ]
    n, k, indices, sampled, ppe = raw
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
    if (
        any(value.dtype.kind not in "iuf" for value in (n, k, sampled, ppe))
        or indices.dtype.kind not in "iu"
    ):
        raise ValidationError(
            "Joint REVEALS draws require numeric arrays and integer site indices"
        )
    if (
        n.ndim != 2
        or n.shape[0] < 2
        or n.shape[1] < 2
        or k.shape != n.shape
        or indices.ndim != 2
        or indices.shape[1] != n.shape[0]
        or not 2 <= indices.shape[0] <= 10_000
        or sampled.shape != (indices.shape[0], *n.shape)
        or ppe.shape != (indices.shape[0], n.shape[1])
    ):
        raise ValidationError("Joint REVEALS draw axes are inconsistent")
    if (
        not np.isfinite(n).all()
        or np.any(n < 0)
        or np.any(n != np.floor(n))
        or not np.isfinite(sampled).all()
        or np.any(sampled < 0)
        or np.any(sampled != np.floor(sampled))
        or not np.isfinite(k).all()
        or np.any(k <= 0)
        or not np.isfinite(ppe).all()
        or np.any(ppe <= 0)
        or np.any(indices < 0)
        or np.any(indices >= n.shape[0])
    ):
        raise ValidationError(
            "Joint REVEALS count totals, PPE or site identities are invalid"
        )
    observed_totals = [_count_total(row) for row in n]
    if any(total == 0 for total in observed_totals) or any(
        _count_total(row) != total
        for replicate in sampled
        for row, total in zip(replicate, observed_totals, strict=True)
    ):
        raise ValidationError("Joint REVEALS count totals are invalid")
    rows = np.arange(indices.shape[0])[:, None]
    closed = _closed_joint_draws(sampled[rows, indices], k[indices], ppe)
    mean = _mean_closed_draws(closed)
    if np.any(np.any(closed > 0, axis=0) & (mean == 0)):
        raise ValidationError(
            "Joint REVEALS positive draw mean rounded to zero",
            reason_code="joint_draw_positive_support_unresolved",
        )
    count, width = closed.shape
    varying = np.any(closed != closed[0], axis=0)
    work = count * (width + width * (width + 1) // 2)
    if (
        closed.dtype == np.dtype(np.float64)
        and work <= JOINT_COVARIANCE_EXACT_WORK_BUDGET
    ):
        covariance = exact_binary64_sample_covariance(closed)
        covariance_status = "exact_stored_binary64"
    else:
        covariance = np.cov(closed, rowvar=False, ddof=1)
        covariance[~varying, :] = 0
        covariance[:, ~varying] = 0
        covariance_status = "floating_point_unverified"
        if not np.isfinite(covariance).all() or np.any(
            (covariance == 0) & varying[:, None] & varying[None, :]
        ):
            raise ValidationError(
                "Joint REVEALS covariance is numerically unresolved",
                reason_code="joint_draw_covariance_unresolved",
            )
    if np.any(
        varying & ((np.diag(covariance) == 0) | ~np.isfinite(np.diag(covariance)))
    ):
        raise ValidationError(
            "Joint REVEALS distinct draw variance rounded to zero",
            reason_code="joint_draw_variance_unresolved",
        )
    if not np.isfinite(covariance).all():
        raise ValidationError(
            "Joint REVEALS covariance is numerically unresolved",
            reason_code="joint_draw_covariance_unresolved",
        )
    standard_error = np.sqrt(np.maximum(np.diag(covariance), 0))
    for value in (closed, mean, covariance, standard_error):
        value.setflags(write=False)
    return JointSiteDrawResult(
        closed, mean, covariance, standard_error, covariance_status=covariance_status
    )
