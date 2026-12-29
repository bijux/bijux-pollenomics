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
    bound. A geometric event lower bound screens a missed touching rim when
    its characteristic displacement is representable. A passed screen and
    the estimated quadrature error are not rigorous accuracy certificates.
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
    if inner == receiver:
        # A receiver in the outer d/2 strip and a displacement in [d, 2d]
        # with outward cosine >= 1/2 reaches the annulus. The event is only
        # used when the full displacement interval lies inside its outer rim.
        maximum_d = min((outer - receiver) / 2, receiver * 2)
        log_d = -math.log(coefficient) / exponent
        if maximum_d > 0 and log_d <= math.log(maximum_d):
            d = math.exp(log_d)
            if d == 0:
                raise ValidationError("circular annulus boundary layer is unresolved")
            if d <= maximum_d:
                relative_depth = (d / receiver) / 2
                strip_fraction = relative_depth * (2 - relative_depth)
                log_hazard = math.log(coefficient) + exponent * math.log(d)
                if not -700 < log_hazard < 700 or strip_fraction == 0:
                    raise ValidationError(
                        "circular annulus boundary layer is unresolved"
                    )
                first_hazard = math.exp(log_hazard)
                log_ratio = exponent * math.log(2)
                probability = math.exp(-first_hazard)
                if log_hazard + log_ratio < 7:
                    difference = first_hazard * math.expm1(log_ratio)
                    probability *= -math.expm1(-difference)
                lower_bound = strip_fraction * probability / 3
                if lower_bound == 0 or factor < lower_bound:
                    raise ValidationError(
                        "circular annulus boundary layer is unresolved"
                    )
    return AnnulusResponse(min(1.0, max(0.0, factor)), estimate)
