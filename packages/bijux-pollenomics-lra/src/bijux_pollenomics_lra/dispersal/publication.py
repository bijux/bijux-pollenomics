"""Literal GPM deposition from the author 2016 REVEALS release."""

from __future__ import annotations

import math

import numpy as np
from scipy.special import gamma, gammainc

from bijux_pollenomics_lra.models.errors import ValidationError


def publication_deposition(
    fall_speed_m_s: np.ndarray,
    radius_m: float,
    basin_type: str,
    wind_speed_m_s: float,
    regional_extent_m: float,
    *,
    stable_peatland: bool = False,
) -> np.ndarray:
    """Evaluate the pinned KPf expression, including its unresolved lake form.

    zipfR Igamma defaults to the lower *unregularized* incomplete gamma. Source
    agreement is not independent confirmation of the author's lake equation.
    """
    if not 0 < radius_m < regional_extent_m:
        raise ValidationError("Basin radius must lie between zero and regional extent")
    b = 75.2 * fall_speed_m_s / wind_speed_m_s
    if basin_type == "peatland":
        if stable_peatland:
            # Keep the small radial increment before the two survivals round.
            ratio = (regional_extent_m - radius_m) / radius_m
            log_ratio = (
                math.log1p(ratio)
                if math.isfinite(ratio)
                else math.log(regional_extent_m) - math.log(radius_m)
            )
            with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                inner_hazard = b * radius_m**0.125
                hazard_increment = inner_hazard * math.expm1(0.125 * log_ratio)
                deposition = np.exp(-inner_hazard) * -np.expm1(-hazard_increment)
            if any(
                not np.isfinite(value).all() or np.any(value < np.finfo(float).tiny)
                for value in (b, inner_hazard, hazard_increment, deposition)
            ):
                raise ValidationError("Peatland deposition is numerically unresolved")
        else:
            deposition = np.exp(-b * radius_m**0.125) - np.exp(
                -b * regional_extent_m**0.125
            )
    elif basin_type == "lake":
        xa = b * (regional_extent_m - radius_m) ** 0.125
        xb = b * (regional_extent_m + radius_m) ** 0.125
        xc = b * (2 * radius_m) ** 0.125
        deposition = (4 * np.pi * radius_m / b**8) * (
            gamma(8) * gammainc(8, xa)
            - gamma(8) * gammainc(8, xb)
            + gamma(8) * gammainc(8, xc)
        )
    else:
        raise ValidationError("Unsupported publication basin type")
    if not np.isfinite(deposition).all() or np.any(deposition <= 0):
        raise ValidationError(
            "Publication deposition factors must be positive and finite"
        )
    return np.asarray(deposition)
