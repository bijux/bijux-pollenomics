"""Conditional likelihood inversion of fixed homogeneous local deposition."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    _refuse_lost_pollen_support,
    finite_number,
    integer,
    vector,
)

PROFILE = "homogeneous-fixed-input-likelihood-v1"
CLOSURE_TOLERANCE = 1e-12
MAX_EXACT_MIXTURE_AXES = 4096
MAX_EXACT_GAP_AXES = 8
MAX_EXACT_COVER_AXES = 8
MAX_EXACT_GAP_BITS = 8192
GAP_PRECISION_GUARD = 8 * np.finfo(float).eps
DEFAULT_MAX_MATRIX_BYTES = 64 * 1024 * 1024


def _admit_matrix(rows: int, columns: int, limit: int, name: str) -> None:
    budget = integer(limit, "max_matrix_bytes", minimum=1)
    size = int(rows) * int(columns) * np.dtype(float).itemsize
    if size > budget:
        raise ValidationError(
            f"{name} matrix requires {size} bytes, exceeding matrix budget {budget}",
            reason_code="likelihood_matrix_budget_exceeded",
        )


@dataclass(frozen=True, slots=True)
class HomogeneousLikelihoodFit:
    """Point fit and floating-point diagnostics, without ecological acceptance."""

    cover: np.ndarray
    predicted: np.ndarray
    mixture: np.ndarray
    mean_negative_log_likelihood: float
    optimality_gap: float
    converged: bool
    exact_composition_fit: bool
    steps: int
    stop_reason: str
    vertex_condition_number: float
    observed_mass: float
    gap_tolerance: float
    profile: str = PROFILE


def _mass(values: np.ndarray, name: str) -> float:
    with np.errstate(over="ignore", invalid="ignore"):
        mass = float(values.sum())
    if not np.isfinite(mass) or mass <= 0:
        raise ValidationError(f"{name} must have finite positive aggregate mass")
    return mass


def _refuse_lost_source_support(values: object, name: str) -> None:
    """Check supported source scalars without reconverting opaque objects."""
    inspectable_source = (
        list(values)
        if isinstance(values, (pd.Index, pd.arrays.NumpyExtensionArray))
        and type(values) in (pd.Index, pd.arrays.NumpyExtensionArray)
        else values
    )
    _refuse_lost_pollen_support(inspectable_source, name)


def _composition(values: object, name: str) -> np.ndarray:
    result = vector(values, name, nonnegative=True).copy()
    _refuse_lost_source_support(values, name)
    if abs(_mass(result, name) - 1.0) > CLOSURE_TOLERANCE:
        raise ValidationError(f"{name} must sum to one within absolute 1e-12")
    return result


def _represented_simplex_gap(
    vertices: np.ndarray, observed: np.ndarray, mixture: np.ndarray
) -> float:
    """Enclose the exact gap for a small, exactly closed binary64 simplex."""
    if len(mixture) > MAX_EXACT_GAP_AXES:
        raise ValidationError(
            "Strict likelihood gap exceeds exact axis budget",
            reason_code="likelihood_gap_precision_unresolved",
        )
    q = [Fraction.from_float(float(value)) for value in observed]
    m = [Fraction.from_float(float(value)) for value in mixture]
    y = [[Fraction.from_float(float(value)) for value in row] for row in vertices]
    if (
        sum(q, Fraction(0)) != 1
        or sum(m, Fraction(0)) != 1
        or any(sum((row[j] for row in y), Fraction(0)) != 1 for j in range(len(m)))
    ):
        raise ValidationError(
            "Strict likelihood gap requires exact represented simplex closure",
            reason_code="likelihood_gap_precision_unresolved",
        )
    pollen = [
        sum((value * weight for value, weight in zip(row, m, strict=True)), Fraction(0))
        for row in y
    ]
    if any(weight and value <= 0 for weight, value in zip(q, pollen, strict=True)):
        raise ValidationError(
            "Strict likelihood gap has invalid positive support",
            reason_code="likelihood_gap_precision_unresolved",
        )
    gradient = []
    for j in range(len(m)):
        value = Fraction(0)
        for i in range(len(q)):
            if q[i]:
                value -= y[i][j] * q[i] / pollen[i]
                if (
                    max(value.numerator.bit_length(), value.denominator.bit_length())
                    > MAX_EXACT_GAP_BITS
                ):
                    raise ValidationError(
                        "Strict likelihood gap exceeds exact arithmetic budget",
                        reason_code="likelihood_gap_precision_unresolved",
                    )
        gradient.append(value)
    minimum = min(gradient)
    gap = Fraction(0)
    for weight, value in zip(m, gradient, strict=True):
        gap += weight * (value - minimum)
        if (
            max(gap.numerator.bit_length(), gap.denominator.bit_length())
            > MAX_EXACT_GAP_BITS
        ):
            raise ValidationError(
                "Strict likelihood gap exceeds exact arithmetic budget",
                reason_code="likelihood_gap_precision_unresolved",
            )
    rounded = float(gap)
    if Fraction.from_float(rounded) < gap:
        rounded = math.nextafter(rounded, math.inf)
    return rounded


def homogeneous_vertices(
    local_coefficients: object,
    regional_deposition: object,
    *,
    max_matrix_bytes: int = DEFAULT_MAX_MATRIX_BYTES,
) -> tuple[np.ndarray, np.ndarray]:
    """Return pure-taxon pollen columns and scaled positive mixture denominators.

    For cover v, p_i=(a_i*v_i+b_i)/sum_j(a_j*v_j+b_j). The host
    binds a_i=PPE_i*sum_r(K_ri*terrestrial_fraction_r), fixed b_i, and their
    common units and taxon order. Each ring has the same local cover.
    Common coefficient scaling leaves pollen fractions and cover unchanged.
    A positive coefficient lost to zero in scaling, or positive vertex support
    lost to zero in division, is refused; nonzero values are not a certificate
    of numerical precision. Detectable nonzero source deposition values that
    round to zero during input conversion are also refused.
    ``max_matrix_bytes`` bounds each constructed dense vertex matrix; input
    conversion and total process memory are outside this admission threshold.
    """
    max_matrix_bytes = integer(max_matrix_bytes, "max_matrix_bytes", minimum=1)
    a = vector(local_coefficients, "local_coefficients", positive=True).copy()
    b = vector(regional_deposition, "regional_deposition", nonnegative=True).copy()
    _refuse_lost_source_support(regional_deposition, "regional_deposition")
    if a.shape != b.shape:
        raise ValidationError("Local and regional coefficients must match taxa")
    _admit_matrix(a.size, a.size, max_matrix_bytes, "Homogeneous vertices")
    scale = max(float(a.max()), float(b.max()))
    positive_regional = b > 0
    with np.errstate(under="ignore"):
        a /= scale
        b /= scale
    if np.any(a <= 0):
        raise ValidationError("Local coefficients underflow under common scaling")
    if np.any(positive_regional & (b == 0)):
        raise ValidationError("Regional coefficients underflow under common scaling")
    background = float(b.sum())
    d = a + background
    with np.errstate(under="ignore"):
        y = (np.diag(a) + b[:, None]) / d[None, :]
    if np.any(np.diag(y) == 0) or any(
        np.any(y[index] == 0) for index in np.flatnonzero(positive_regional)
    ):
        raise ValidationError("Positive homogeneous vertex support rounded to zero")
    if (
        not np.isfinite(d).all()
        or np.any(d <= 0)
        or not np.isfinite(y).all()
        or np.any(y < 0)
        or not np.allclose(y.sum(axis=0), 1.0, rtol=0, atol=CLOSURE_TOLERANCE)
    ):
        raise ValidationError("Invalid normalized homogeneous vertices")
    return y, d


def homogeneous_cover_to_mixture(
    cover: object,
    local_coefficients: object,
    regional_deposition: object,
    *,
    max_matrix_bytes: int = DEFAULT_MAX_MATRIX_BYTES,
) -> np.ndarray:
    """Apply the change of variables while retaining positive representable shares.

    Detectable nonzero source cover values that round to zero are refused.
    A scaled fallback handles lost intermediate products. Subnormal final shares
    are resolved from binary64 cover and computed denominators using bounded
    exact work; positive shares that round to zero are refused. Other values are
    not certified precision bounds.
    ``max_matrix_bytes`` applies to the constructed dense vertex matrix.
    """
    max_matrix_bytes = integer(max_matrix_bytes, "max_matrix_bytes", minimum=1)
    v = _composition(cover, "cover")
    _, d = homogeneous_vertices(
        local_coefficients, regional_deposition, max_matrix_bytes=max_matrix_bytes
    )
    if v.shape != d.shape:
        raise ValidationError("Cover and coefficient dimensions must match")
    with np.errstate(under="ignore"):
        mixture = v * d
    active = v > 0
    if not np.any(active & (mixture < np.finfo(mixture.dtype).tiny)):
        with np.errstate(under="ignore"):
            result = mixture / _mass(mixture, "mixture")
        if not np.any(active & (result < np.finfo(result.dtype).tiny)):
            return np.asarray(result)

    # Divide by the largest product before materializing any tiny products.
    # Normalizing the mantissa keeps every relative weight at most one.
    v_mantissa, v_exponent = np.frexp(v[active])
    d_mantissa, d_exponent = np.frexp(d[active])
    mantissa, shift = np.frexp(v_mantissa * d_mantissa)
    exponent = v_exponent + d_exponent + shift
    largest_exponent = int(exponent.max())
    largest_mantissa = float(mantissa[exponent == largest_exponent].max())
    with np.errstate(under="ignore"):
        scaled = np.ldexp(mantissa / largest_mantissa, exponent - largest_exponent)
        result = np.zeros_like(v)
        relative = mantissa / largest_mantissa
        result[active] = np.ldexp(
            relative / _mass(scaled, "scaled mixture"), exponent - largest_exponent
        )
    unresolved = active & (result < np.finfo(result.dtype).tiny)
    if np.any(unresolved):
        if v.size > MAX_EXACT_MIXTURE_AXES:
            raise ValidationError("Exact mixture support exceeds its axis budget")
        weights = [
            Fraction.from_float(float(value)) * Fraction.from_float(float(denom))
            for value, denom in zip(v, d, strict=True)
        ]
        total = sum(weights, Fraction(0))
        for index in np.flatnonzero(unresolved):
            result[index] = float(weights[index] / total)
        if np.any(active & (result == 0)):
            raise ValidationError("Positive cover has unrepresentable mixture share")
    return result


def _cover(mixture: np.ndarray, denominators: np.ndarray) -> np.ndarray:
    # Zero-mixture taxa have zero cover and must not set reciprocal scale.
    # Evaluate only active entries: dividing by an inactive tiny denominator
    # can overflow before multiplication by its zero mixture weight.
    active = mixture > 0
    weights = np.zeros_like(mixture)
    with np.errstate(under="ignore"):
        weights[active] = mixture[active] * (
            float(denominators[active].min()) / denominators[active]
        )
        cover = weights / _mass(weights, "cover")
    if not np.any(active & (cover < np.finfo(cover.dtype).tiny)):
        return cover
    # Rescale quotients before multiplication so a tiny intermediate does not
    # erase a representable cover component.
    mixture_mantissa, mixture_exponent = np.frexp(mixture[active])
    denominator_mantissa, denominator_exponent = np.frexp(denominators[active])
    exponent = mixture_exponent - denominator_exponent
    with np.errstate(under="ignore"):
        scaled = np.ldexp(
            mixture_mantissa / denominator_mantissa, exponent - exponent.max()
        )
        scaled /= _mass(scaled, "scaled cover")
    cover[active] = scaled
    if not np.any(active & (cover < np.finfo(cover.dtype).tiny)):
        return cover
    if np.count_nonzero(active) > MAX_EXACT_COVER_AXES:
        raise ValidationError(
            "Exact cover support exceeds its axis budget",
            reason_code="likelihood_cover_support_unresolved",
        )
    fractions = [
        Fraction.from_float(float(m)) / Fraction.from_float(float(d))
        for m, d in zip(mixture[active], denominators[active], strict=True)
    ]
    total = sum(fractions, Fraction(0))
    cover[active] = [float(value / total) for value in fractions]
    if np.any(active & (cover == 0)):
        raise ValidationError(
            "Positive mixture has unrepresentable cover",
            reason_code="likelihood_cover_support_unresolved",
        )
    return cover


def fit_homogeneous_likelihood(
    observed_weights: object,
    local_coefficients: object,
    regional_deposition: object,
    *,
    gap_tolerance: float = 1e-7,
    max_steps: int = 10000,
    max_condition_number: float = 1e12,
    max_matrix_bytes: int = DEFAULT_MAX_MATRIX_BYTES,
) -> HomogeneousLikelihoodFit:
    """Fit the convex mean negative log likelihood over pure-taxon mixtures.

    Weights must be finite, nonnegative and have finite positive total mass.
    Detectable nonzero source weights that round to zero are refused.
    They represent a multinomial sampling likelihood only when they are actual
    integer counts; fractions give the same point objective but no count
    uncertainty. Zero-weight taxa use no pseudocount. This is a new estimator,
    separate from the source-compatible log-Euclidean LOVE profile.

    The simplex first-order gap bounds objective suboptimality in exact
    arithmetic. ``converged`` records a floating-point check, not a rigorous
    interval certificate or a bound on vegetation error. Dominant background
    can obscure cover even when this check passes. Numerically ill-conditioned
    vertices are refused under the declared condition limit. Geometry, PPE,
    regional deposition and taxon eligibility are fixed, not inferred here.
    ``max_matrix_bytes`` controls the per-matrix vertex admission threshold,
    not total memory, solver workspace, computation time or a biological limit.

    Each pairwise simplex step uses at most 100 scalar root iterations. The
    returned stop reason and actual steps preserve exhaustion/nonconvergence.
    """
    max_matrix_bytes = integer(max_matrix_bytes, "max_matrix_bytes", minimum=1)
    n = vector(observed_weights, "observed_weights", nonnegative=True).copy()
    _refuse_lost_source_support(observed_weights, "observed_weights")
    mass = _mass(n, "observed_weights")
    tolerance = finite_number(
        gap_tolerance, "gap_tolerance", minimum=0, strict_minimum=True
    )
    limit = integer(max_steps, "max_steps", minimum=0)
    condition_limit = finite_number(
        max_condition_number, "max_condition_number", minimum=1
    )
    y, d = homogeneous_vertices(
        local_coefficients, regional_deposition, max_matrix_bytes=max_matrix_bytes
    )
    if n.shape != d.shape:
        raise ValidationError("Observed weights and coefficients must match taxa")
    condition = float(np.linalg.cond(y))
    if not np.isfinite(condition) or condition > condition_limit:
        raise ValidationError(
            "Homogeneous vertices exceed the numerical condition limit",
            reason_code="homogeneous_likelihood_ill_conditioned",
        )
    q = n / mass
    keep = n > 0
    if np.any(q[keep] <= 0) or not np.isclose(
        q.sum(), 1.0, rtol=0, atol=CLOSURE_TOLERANCE
    ):
        raise ValidationError("Observed positive weights underflow on normalization")
    try:
        inverse = np.linalg.solve(y, q)
    except np.linalg.LinAlgError as exc:
        raise ValidationError(
            "Homogeneous vertex inversion is numerically singular",
            reason_code="homogeneous_likelihood_ill_conditioned",
        ) from exc
    if (
        np.isfinite(inverse).all()
        and np.all(inverse >= 0)
        and abs(float(inverse.sum()) - 1.0) <= CLOSURE_TOLERANCE
    ):
        mixture = inverse / _mass(inverse, "inverse mixture")
    else:
        mixture = np.full(n.size, 1.0 / n.size)

    def gradient(point: np.ndarray) -> np.ndarray:
        pollen = y @ point
        if not np.isfinite(pollen).all() or np.any(pollen[keep] <= 0):
            raise ValidationError(
                "Positive-weight taxon has invalid fitted probability"
            )
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            result = -(y[keep].T @ (q[keep] / pollen[keep]))
        if not np.isfinite(result).all():
            raise ValidationError("Homogeneous likelihood gradient is nonfinite")
        return np.asarray(result)

    steps = 0
    stop = "step_limit"
    for _ in range(limit):
        g = gradient(mixture)
        current_gap = float(g @ mixture - g.min())
        if not np.isfinite(current_gap) or current_gap < -CLOSURE_TOLERANCE:
            raise ValidationError("Invalid homogeneous likelihood optimality gap")
        if tolerance < GAP_PRECISION_GUARD and current_gap <= GAP_PRECISION_GUARD:
            current_gap = _represented_simplex_gap(y, q, mixture)
            if current_gap > tolerance:
                raise ValidationError(
                    "Strict likelihood descent direction is numerically unresolved",
                    reason_code="likelihood_gap_precision_unresolved",
                )
        if current_gap <= tolerance:
            stop = "gap_tolerance"
            break
        toward = int(np.argmin(g))
        active = np.flatnonzero(mixture > 0)
        away = int(active[np.argmax(g[active])])
        maximum = float(mixture[away])
        pollen = y @ mixture
        direction = y[:, toward] - y[:, away]

        def derivative(
            step: float,
            *,
            pollen: np.ndarray = pollen,
            direction: np.ndarray = direction,
        ) -> float:
            p = pollen + step * direction
            if np.any(p[keep] <= 0):
                return float("inf")
            return float(-q[keep] @ (direction[keep] / p[keep]))

        if derivative(maximum) <= 0:
            step = maximum
        else:
            try:
                step = float(
                    brentq(
                        derivative,
                        0.0,
                        maximum,
                        # Line precision scales with the available mass. The
                        # final objective gap still controls convergence.
                        xtol=max(np.finfo(float).eps * maximum, np.finfo(float).tiny),
                        rtol=4 * np.finfo(float).eps,
                        maxiter=100,
                    )
                )
            except (ValueError, RuntimeError):
                stop = "line_search_failed"
                break
        if step <= 0 or not np.isfinite(step):
            stop = "line_search_stalled"
            break
        mixture[toward] += step
        mixture[away] -= step
        steps += 1

    mixture = _composition(mixture, "fitted mixture")
    predicted = _composition(y @ mixture, "fitted pollen")
    cover = _composition(_cover(mixture, d), "fitted cover")
    replayed_mixture = homogeneous_cover_to_mixture(
        cover,
        local_coefficients,
        regional_deposition,
        max_matrix_bytes=max_matrix_bytes,
    )
    if not np.array_equal(replayed_mixture > 0, mixture > 0) or not np.allclose(
        replayed_mixture, mixture, rtol=CLOSURE_TOLERANCE, atol=0
    ):
        raise ValidationError("Homogeneous mixture/cover round trip is unstable")
    g = gradient(mixture)
    raw_gap = float(g @ mixture - g.min())
    nll = float(-q[keep] @ np.log(predicted[keep]))
    if not np.isfinite(raw_gap) or raw_gap < -CLOSURE_TOLERANCE or not np.isfinite(nll):
        raise ValidationError("Invalid final homogeneous likelihood diagnostics")
    gap = max(0.0, raw_gap)
    if tolerance < GAP_PRECISION_GUARD and gap <= GAP_PRECISION_GUARD:
        gap = _represented_simplex_gap(y, q, mixture)
    converged = gap <= tolerance
    if converged:
        stop = "gap_tolerance"
    exact = bool(np.allclose(predicted, q, rtol=0, atol=CLOSURE_TOLERANCE))
    for value in (cover, predicted, mixture):
        value.setflags(write=False)
    return HomogeneousLikelihoodFit(
        cover,
        predicted,
        mixture,
        nll,
        gap,
        converged,
        exact,
        steps,
        stop,
        condition,
        mass,
        tolerance,
    )
