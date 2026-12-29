"""A conditional isotropic GPM response for a circular receiving basin."""

from __future__ import annotations

from dataclasses import dataclass
import math
import sys
import warnings

from scipy.integrate import IntegrationWarning, quad

from bijux_pollenomics_lra.dispersal.kernels import (
    _gpm_point_interval_difference,
    _gpm_resolved_coefficient,
    gpm_values,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import finite_number


@dataclass(frozen=True)
class AnnulusResponse:
    """Disk-averaged factor and a nonrigorous adaptive quadrature error estimate."""

    factor: float
    estimated_absolute_error: float


def _circle_fraction(radius: float, distance: float, receiver_offset: float) -> float:
    if distance + receiver_offset <= radius:
        return 1.0
    if abs(distance - receiver_offset) >= radius:
        return 0.0
    cosine = (
        radius * radius - distance * distance - receiver_offset * receiver_offset
    ) / (2 * distance * receiver_offset)
    return 1.0 - math.acos(max(-1.0, min(1.0, cosine))) / math.pi


def circular_receiver_annulus(
    *,
    receiver_radius_m: float,
    inner_radius_m: float,
    outer_radius_m: float,
    fall_speed_m_s: float,
    diffusion_coefficient: float,
    turbulence_parameter: float,
    wind_speed_m_s: float,
    absolute_tolerance: float = 1e-9,
    relative_tolerance: float = 1e-8,
    quadrature_limit: int = 100,
) -> AnnulusResponse:
    """Integrate a homogeneous land annulus over a uniformly weighted disk.

    This independently declared geometry interprets source GPM survival as a
    stationary isotropic radial displacement law. It does not reproduce the
    historical lake algorithm or establish a physical receiving radius. For a
    point receiver, the zero quadrature estimate is not a floating-point error
    bound. Displacement-scale partitions expose narrow receiver rims to the
    quadrature; unrepresentable scales and failed convergence are refused.
    The estimate is not a rigorous bound on numerical error.
    """
    receiver = finite_number(receiver_radius_m, "receiver_radius_m", minimum=0)
    inner = finite_number(inner_radius_m, "inner_radius_m", minimum=0)
    outer = finite_number(outer_radius_m, "outer_radius_m", minimum=0)
    fall = finite_number(
        fall_speed_m_s, "fall_speed_m_s", minimum=0, strict_minimum=True
    )
    diffusion = finite_number(
        diffusion_coefficient, "diffusion_coefficient", minimum=0, strict_minimum=True
    )
    turbulence = finite_number(
        turbulence_parameter, "turbulence_parameter", minimum=0, strict_minimum=True
    )
    wind = finite_number(
        wind_speed_m_s, "wind_speed_m_s", minimum=0, strict_minimum=True
    )
    abs_tol = finite_number(
        absolute_tolerance, "absolute_tolerance", minimum=0, strict_minimum=True
    )
    rel_tol = finite_number(
        relative_tolerance, "relative_tolerance", minimum=0, strict_minimum=True
    )
    if receiver > inner or inner >= outer:
        raise ValidationError("land annulus requires 0 <= receiver <= inner < outer")
    if (
        isinstance(quadrature_limit, bool)
        or not isinstance(quadrature_limit, int)
        or not 20 <= quadrature_limit <= 1000
    ):
        raise ValidationError("quadrature_limit must be an integer from 20 to 1000")

    if receiver == 0.0:
        inner_survival = float(gpm_values(inner, fall, diffusion, turbulence, wind))
        outer_survival = float(gpm_values(outer, fall, diffusion, turbulence, wind))
        try:
            # Use one evaluation law across all point widths; switching on a
            # rounded subtraction can itself make nested annuli non-monotone.
            factor = _gpm_point_interval_difference(
                inner, outer, fall, diffusion, turbulence, wind
            )
        except (OverflowError, ZeroDivisionError):
            if outer_survival == 0.0 and inner_survival >= sys.float_info.min:
                # Preserve the resolved wide-ring value when the evaluated tail
                # underflows and the inner survival remains normal.
                factor = inner_survival
            else:
                raise ValidationError(
                    "GPM point annulus is numerically unresolved"
                ) from None
        if not math.isfinite(factor) or not 0.0 < factor <= 1.0:
            raise ValidationError("GPM point annulus is numerically unresolved")
        return AnnulusResponse(factor, 0.0)

    coefficient, exponent = _gpm_resolved_coefficient(fall, diffusion, turbulence, wind)

    # Resolve the receiver-area layers where a typical displacement crosses a
    # land boundary. Adaptive quadrature can otherwise miss a thin rim entirely.
    area_breaks: set[float] = set()
    max_distance = outer + receiver
    if not math.isfinite(max_distance):
        raise ValidationError("circular annulus distance scale is unresolved")
    for q in (0.01, 0.1, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0):
        log_distance = (math.log(q) - math.log(coefficient)) / exponent
        if log_distance >= math.log(max_distance):
            continue
        try:
            distance = math.exp(log_distance)
        except OverflowError as error:
            raise ValidationError(
                "circular annulus distance scale is unresolved"
            ) from error
        for boundary in (inner, outer):
            offset = boundary - distance
            if q >= 1.0 and boundary == receiver and offset == receiver:
                raise ValidationError("circular annulus boundary layer is unresolved")
            if 0.0 < offset < receiver:
                point = (offset / receiver) ** 2
                if 0.0 < point < 1.0:
                    area_breaks.add(point)
                elif q >= 1.0:
                    raise ValidationError(
                        "circular annulus boundary layer is unresolved"
                    )
    if len(area_breaks) >= quadrature_limit:
        raise ValidationError(
            "circular annulus boundary layers exceed quadrature limit"
        )

    def hazard(distance: float) -> float:
        value = float(coefficient * distance**exponent)
        if not math.isfinite(value):
            raise ValidationError("GPM distance transform is numerically unresolved")
        return value

    largest_inner_error = 0.0

    def at_receiver_area(z: float) -> float:
        nonlocal largest_inner_error
        offset = receiver * math.sqrt(z)
        if offset == 0.0:
            return math.exp(-hazard(inner)) - math.exp(-hazard(outer))
        boundaries = sorted(
            {
                hazard(inner - offset),
                hazard(inner + offset),
                hazard(max(0.0, outer - offset)),
                hazard(outer + offset),
            }
        )
        total = 0.0
        local_error = 0.0
        for left, right in zip(boundaries, boundaries[1:], strict=False):
            if left >= 745.0:
                continue

            def integrand(q: float) -> float:
                distance = (q / coefficient) ** (1.0 / exponent)
                fraction = _circle_fraction(outer, distance, offset) - _circle_fraction(
                    inner, distance, offset
                )
                return math.exp(-q) * fraction

            value, error = quad(
                integrand,
                left,
                min(right, 745.0),
                epsabs=abs_tol / 4.0,
                epsrel=rel_tol,
                limit=quadrature_limit,
            )
            total += value
            local_error += error
        largest_inner_error = max(largest_inner_error, local_error)
        return total

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", IntegrationWarning)
            factor, outer_error = quad(
                at_receiver_area,
                0.0,
                1.0,
                points=sorted(area_breaks) or None,
                epsabs=abs_tol,
                epsrel=rel_tol,
                limit=quadrature_limit,
            )
    except (IntegrationWarning, OverflowError, ZeroDivisionError) as error:
        raise ValidationError("circular annulus quadrature did not converge") from error
    estimate = outer_error + largest_inner_error
    if (
        not (math.isfinite(factor) and math.isfinite(estimate))
        or not -abs_tol <= factor <= 1.0 + abs_tol
    ):
        raise ValidationError("circular annulus response is numerically invalid")
    return AnnulusResponse(min(1.0, max(0.0, factor)), estimate)
