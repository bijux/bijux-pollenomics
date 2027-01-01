"""Conditional component-scale diagnostics for propagated covariance.

The budget assumes binary64 round-to-nearest matrix products with gradual
underflow and at most a multiply and add per term. First-stage nonzero
products must have modeled relative product precision of at least 1e-10;
final-stage underflow is included in the local absolute error allowance.
Source asymmetry is accounted for separately. The PSD check uses a symmetric
midpoint only for its diagnostic and retains the original result. This is a
conditional numeric support policy, not a BLAS proof, primitive-input error
bound, source-accuracy claim, or guarantee of the sign of a cancelled value.
Removing a nonzero unresolved row from that diagnostic additionally requires
its own modeled absolute-product scale and error/scale no greater than 1e-10;
an unrelated large variance cannot provide this support.
The correlation-scale midpoint diagnostic refuses uncertainty of 1e-8 or
more and a minimum eigenvalue below -1e-10 independently of that uncertainty;
its capped boundary band is a practical check, not an eigensolver certificate.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
import sys

import numpy as np
from numpy.typing import NDArray

from bijux_pollenomics_lra.models.errors import ValidationError

FloatArray = NDArray[np.float64]
_ETA = float.fromhex("0x0.0000000000001p-1022")
_UNIT = 2.0**-53
# A supported nonzero intermediate product must retain at least 1e-10
# relative precision under the worst binary64 half-subnormal rounding error.
_MIN_PRODUCT = Fraction.from_float(_ETA) / (2 * Fraction(1, 10**10))


@dataclass(frozen=True)
class PropagatedBlock:
    """A computed block and separately qualified arithmetic/source budgets."""

    value: FloatArray
    arithmetic: FloatArray
    input_asymmetry: FloatArray
    component_scale: FloatArray | None = None


def _gamma(operations: int) -> float:
    product = operations * _UNIT
    if product >= 1:
        raise ValidationError("Covariance operation budget is unsupported")
    return float(np.nextafter(product / (1 - product), np.inf))


def _up(value: FloatArray) -> FloatArray:
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        return np.nextafter(value, np.inf)


def _lower_scale(variance: FloatArray) -> FloatArray:
    """Lower-bound pairwise square-root scales under the stated rounding model."""
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        roots = np.nextafter(np.sqrt(variance), 0.0)
        result: FloatArray = np.nextafter(roots[:, None] * roots[None, :], 0.0)
        return result


def _upper_dot(left: FloatArray, right: FloatArray) -> FloatArray:
    """Conditional outward upper estimate for a nonnegative matrix product."""
    count = left.shape[1]
    if count == 0:
        return np.zeros((left.shape[0], right.shape[1]), dtype=np.float64)
    gamma = _gamma(2 * count)
    support = np.any(left > 0, axis=1)[:, None] & np.any(right > 0, axis=0)[None, :]
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        measured = left @ right
        denominator = np.nextafter(1.0 - gamma, 0.0)
        result = np.where(
            support, _up(_up(measured + 2 * count * _ETA) / denominator), 0.0
        )
    if not np.isfinite(result).all():
        raise ValidationError("Covariance roundoff budget is not representable")
    return result


def _supported_products(left: FloatArray, right: FloatArray) -> None:
    """Refuse participating products without the declared intermediate precision."""
    for axis in range(left.shape[1]):
        a = np.abs(left[:, axis])
        b = np.abs(right[axis, :])
        a = a[a != 0]
        b = b[b != 0]
        if not a.size or not b.size:
            continue
        smallest = Fraction.from_float(float(a.min())) * Fraction.from_float(
            float(b.min())
        )
        if smallest < _MIN_PRODUCT:
            raise ValidationError(
                "Covariance intermediate product precision is unsupported"
            )


def narrow_panel_counts(counts: np.ndarray, label: str) -> FloatArray:
    """Check the represented nonnegative count domain before binary64 conversion."""
    if counts.dtype.kind not in "iuf":
        raise ValidationError(f"{label} counts require a numeric array")
    if (
        not np.isfinite(counts).all()
        or np.any(counts < 0)
        or np.any(counts >= np.float64(2**53))
        or (counts.dtype.kind == "f" and np.any(counts != np.floor(counts)))
    ):
        raise ValidationError(
            f"{label} counts require exact nonnegative panel integers below 2**53"
        )
    return np.asarray(counts, dtype=np.float64)


def _require_resolved_variance(
    jacobian: FloatArray, covariance: FloatArray, value: FloatArray
) -> None:
    """Distinguish represented nonzero marginal variance from exact zero."""
    for row_index in np.flatnonzero(np.diag(value) <= 0):
        active = np.flatnonzero(jacobian[row_index])
        coefficients = {
            index: Fraction.from_float(float(jacobian[row_index, index]))
            for index in active
        }
        exact = sum(
            coefficients[left]
            * Fraction.from_float(float(covariance[left, right]))
            * coefficients[right]
            for left in active
            for right in active
            if covariance[left, right] != 0
        )
        if 0 < exact < Fraction.from_float(_ETA):
            raise ValidationError("Covariance marginal variance lost resolution")


def propagate_block(
    jacobian: FloatArray,
    covariance: FloatArray,
    *,
    require_resolved_variance: bool = False,
) -> PropagatedBlock:
    """Compute one unchanged ordered block and its conditional error model."""
    j = np.asarray(jacobian, dtype=np.float64)
    c = np.asarray(covariance, dtype=np.float64)
    if (
        j.ndim != 2
        or c.shape != (j.shape[1], j.shape[1])
        or not np.isfinite(j).all()
        or not np.isfinite(c).all()
    ):
        raise ValidationError("Covariance propagation operands are invalid")
    if sys.float_info.radix != 2 or sys.float_info.rounds != 1:
        raise ValidationError("Covariance floating-point runtime is unsupported")
    n = j.shape[1]
    active = np.any(j != 0, axis=0)
    _supported_products(j, c[:, active])
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        intermediate = j @ c
    if not np.isfinite(intermediate).all():
        raise ValidationError("Covariance intermediate is not finite")
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        value = intermediate @ j.T
        skew = np.abs(c - c.T)
        skew = np.where(skew > 0, _up(skew), 0.0)
    if not np.isfinite(value).all() or not np.isfinite(skew).all():
        raise ValidationError("Covariance result is not finite")
    if require_resolved_variance:
        _require_resolved_variance(j, c, value)
    absolute_j = np.abs(j)
    gamma = _gamma(2 * n)
    first = _upper_dot(absolute_j, np.abs(c))
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        padding = np.nextafter(2 * n * _ETA / np.nextafter(1 - gamma, 0.0), np.inf)
        first_product = np.where(first > 0, _up(gamma * first), 0.0)
        first_error = np.where(first > 0, _up(first_product + padding), 0.0)
    propagated = _upper_dot(first_error, absolute_j.T)
    second = _upper_dot(np.abs(intermediate), absolute_j.T)
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        second_product = np.where(second > 0, _up(gamma * second), 0.0)
        second_error = np.where(second > 0, _up(second_product + padding), 0.0)
        error = np.where(
            (propagated + second_error) > 0, _up(propagated + second_error), 0.0
        )
    source_asymmetry = _upper_dot(_upper_dot(absolute_j, skew), absolute_j.T)
    component_scale = _upper_dot(first, absolute_j.T)
    if not np.isfinite(error).all() or not np.isfinite(source_asymmetry).all():
        raise ValidationError("Covariance precision budget is not finite")
    return PropagatedBlock(value, error, source_asymmetry, component_scale)


def midpoint_for_psd(matrix: FloatArray) -> FloatArray:
    """Construct a symmetric diagnostic without changing the returned matrix."""
    a = np.asarray(matrix, dtype=np.float64)
    if a.ndim != 2 or a.shape[0] != a.shape[1] or not np.isfinite(a).all():
        raise ValidationError("Covariance diagnostic matrix is invalid")
    b = a.T
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        midpoint = a / 2 + b / 2
    same = a == b
    midpoint[same] = a[same]
    small = (a != b) & (
        ((np.abs(a) < 2 * sys.float_info.min) & (np.abs(b) < 4 * sys.float_info.min))
        | ((np.abs(b) < 2 * sys.float_info.min) & (np.abs(a) < 4 * sys.float_info.min))
    )
    for i, k in np.argwhere(small):
        exact = (
            Fraction.from_float(float(a[i, k])) + Fraction.from_float(float(b[i, k]))
        ) / 2
        rounded = float(exact)
        if exact and rounded == 0:
            raise ValidationError("Covariance PSD midpoint is not representable")
        midpoint[i, k] = rounded
    if not np.isfinite(midpoint).all() or not np.array_equal(midpoint, midpoint.T):
        raise ValidationError("Covariance PSD midpoint is unsupported")
    return midpoint


def validate_block(block: PropagatedBlock) -> None:
    """Check local modeled symmetry and a conditional midpoint PSD diagnostic."""
    value, error, source = block.value, block.arithmetic, block.input_asymmetry
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        partial = source + error
        partial = np.where(partial > 0, _up(partial), 0.0)
        total = partial + error.T
        allowance = np.where(total > 0, _up(total), 0.0)
        difference = np.abs(value - value.T)
        difference = np.where(difference > 0, _up(difference), 0.0)
    if (
        not np.isfinite(allowance).all()
        or not np.isfinite(difference).all()
        or np.any(difference > allowance)
    ):
        raise ValidationError("Propagated covariance is not supported symmetric")
    diagnostic = midpoint_for_psd(value)
    symmetric_error = np.maximum(error, error.T)
    if not np.isfinite(symmetric_error).all():
        raise ValidationError("Covariance PSD error budget is not finite")
    variance = np.diag(diagnostic).copy()
    # A numerically unresolved zero row can be omitted from the diagnostic
    # only when every removed entry lies inside its component error budget.
    uncertain = np.abs(variance) <= np.diag(symmetric_error)
    removable = np.array(
        [
            uncertain[i] and np.all(np.abs(diagnostic[i]) <= symmetric_error[i])
            for i in range(len(variance))
        ],
        dtype=bool,
    )
    removed_values = removable[:, None] & (diagnostic != 0)
    if np.any(removed_values):
        scale = block.component_scale
        if scale is None or scale.shape != value.shape:
            raise ValidationError("Covariance zero-row precision is unsupported")
        local_scale = scale[removed_values]
        local_error = symmetric_error[removed_values]
        with np.errstate(
            over="ignore", under="ignore", divide="ignore", invalid="ignore"
        ):
            relative = _up(local_error / local_scale)
        if (
            not np.isfinite(local_scale).all()
            or np.any(local_scale <= 0)
            or not np.isfinite(relative).all()
            or np.any(relative > 1e-10)
        ):
            raise ValidationError("Covariance zero-row precision is unsupported")
    diagnostic[removable, :] = 0.0
    diagnostic[:, removable] = 0.0
    variance[removable] = 0.0
    if np.any(variance < 0) or np.any(
        (variance == 0) & np.any(diagnostic != 0, axis=1)
    ):
        raise ValidationError("Propagated covariance midpoint is not supported PSD")
    active = variance > 0
    if np.any(active):
        matrix = diagnostic[np.ix_(active, active)]
        error_matrix = symmetric_error[np.ix_(active, active)]
        with np.errstate(
            over="ignore", under="ignore", divide="ignore", invalid="ignore"
        ):
            sd = np.sqrt(variance[active])
            denominator = sd[:, None] * sd[None, :]
            correlation = matrix / denominator
            denominator_lower = _lower_scale(variance[active])
            roots_upper = _up(sd)
            denominator_upper = _up(roots_upper[:, None] * roots_upper[None, :])
            source_error = np.where(
                error_matrix > 0, _up(error_matrix / denominator_lower), 0.0
            )
            scale_width = _up(denominator_upper - denominator_lower)
            scale_error = np.where(
                correlation != 0,
                _up(np.abs(correlation) * _up(scale_width / denominator_lower)),
                0.0,
            )
            relative_error = np.where(
                (source_error > 0) | (scale_error > 0),
                _up(source_error + scale_error),
                0.0,
            )
        if (
            not np.isfinite(correlation).all()
            or not np.isfinite(relative_error).all()
            or np.any(denominator == 0)
            or np.any(denominator_lower == 0)
        ):
            raise ValidationError("Covariance PSD scale is unsupported")
        row_norm = max(math.fsum(abs(float(v)) for v in row) for row in correlation)
        error_norm = max(math.fsum(float(v) for v in row) for row in relative_error)
        if error_norm > 0:
            error_norm = float(np.nextafter(error_norm, np.inf))
        if error_norm >= 1e-8:
            raise ValidationError("Covariance PSD precision is unresolved")
        # This bounded ambiguity band is a practical diagnostic policy, not
        # an eigensolver error bound. It cannot engulf a valid zero eigenvalue.
        tolerance = 1e-12 + error_norm
        margin = min(32 * correlation.shape[0] * _UNIT * row_norm, tolerance / 4)
        try:
            minimum = float(np.linalg.eigvalsh(correlation).min())
        except np.linalg.LinAlgError as exc:
            raise ValidationError("Covariance PSD diagnostic failed") from exc
        if minimum < -1e-10:
            raise ValidationError("Propagated covariance midpoint is not supported PSD")
        if minimum < -tolerance - margin:
            raise ValidationError("Propagated covariance midpoint is not supported PSD")
        if minimum <= -tolerance + margin:
            raise ValidationError("Covariance PSD precision is unresolved")


def closure_matrix(cover: FloatArray) -> FloatArray:
    """Differentiate closure with a stable complement for a dominant share."""
    closure = np.eye(len(cover)) - cover[:, None]
    if len(cover) == 2:
        # Complementary output rows share each represented column magnitude.
        closure[0, 0], closure[1, 1] = cover[1], cover[0]
    else:
        for axis in np.flatnonzero(cover > 0.5):
            # Summing the other nonnegative shares avoids subtracting a
            # rounded dominant share. At most one share exceeds one half.
            closure[axis, axis] = math.fsum(
                float(share) for index, share in enumerate(cover) if index != axis
            )
    return closure


def ppe_jacobian(closure: FloatArray, cover: FloatArray, ppe: FloatArray) -> FloatArray:
    """Preserve PPE derivatives while refusing unsupported lost intermediates."""
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        ratio = cover / ppe
        result = -closure * ratio[None, :]
    if not np.isfinite(ratio).all() or not np.isfinite(result).all():
        raise ValidationError("PPE covariance derivative is not finite")
    threshold = float(_MIN_PRODUCT)
    for column in np.flatnonzero((cover != 0) & (np.abs(ratio) <= 2 * threshold)):
        exact = Fraction.from_float(float(cover[column])) / Fraction.from_float(
            float(ppe[column])
        )
        if abs(exact) < _MIN_PRODUCT:
            raise ValidationError("PPE covariance derivative precision is unsupported")
    possible = (
        (closure != 0) & (ratio[None, :] != 0) & (np.abs(result) <= 2 * threshold)
    )
    for row, column in np.argwhere(possible):
        exact = Fraction.from_float(float(closure[row, column])) * Fraction.from_float(
            float(ratio[column])
        )
        if abs(exact) < _MIN_PRODUCT:
            raise ValidationError("PPE covariance derivative precision is unsupported")
    return result


def sum_blocks(blocks: tuple[PropagatedBlock, ...]) -> PropagatedBlock:
    """Accumulate unchanged blocks and their conditional error allowances."""
    if not blocks:
        raise ValidationError("Covariance accumulation requires blocks")
    shape = blocks[0].value.shape
    value = np.zeros(shape, dtype=np.float64)
    error = np.zeros(shape, dtype=np.float64)
    source = np.zeros(shape, dtype=np.float64)
    scale: FloatArray | None = np.zeros(shape, dtype=np.float64)
    for block in blocks:
        if (
            block.value.shape != shape
            or block.arithmetic.shape != shape
            or block.input_asymmetry.shape != shape
        ):
            raise ValidationError("Covariance accumulation axes differ")
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            rounded = value + block.value
            active = (value != 0) & (block.value != 0)
            term = np.where(
                active,
                _up(_UNIT * _up(np.abs(value) + np.abs(block.value)) + _ETA),
                0.0,
            )
            addition = error + block.arithmetic
            addition = np.where(addition > 0, _up(addition), 0.0)
            error = np.where((addition + term) > 0, _up(addition + term), 0.0)
            source = source + block.input_asymmetry
            source = np.where(source > 0, _up(source), 0.0)
            if scale is not None:
                if (
                    block.component_scale is None
                    or block.component_scale.shape != shape
                ):
                    scale = None
                else:
                    if not np.isfinite(block.component_scale).all() or np.any(
                        block.component_scale < 0
                    ):
                        raise ValidationError("Covariance component scale is invalid")
                    scale = scale + block.component_scale
                    scale = np.where(scale > 0, _up(scale), 0.0)
        if (
            not np.isfinite(rounded).all()
            or not np.isfinite(error).all()
            or not np.isfinite(source).all()
            or (scale is not None and not np.isfinite(scale).all())
        ):
            raise ValidationError("Covariance accumulation precision is unsupported")
        value = rounded
    return PropagatedBlock(value, error, source, scale)
