"""One full-precision geographic support separation shared by experiments and evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Protocol

from ....core.geospatial.distance import wgs84_inverse_geodesic
from ..contracts import ValidationRefusal, finite_number


class GeographicSupport(Protocol):
    """Read-only bounded footprint interface; chronology remains a separate contract."""

    @property
    def latitude(self) -> float: ...

    @property
    def longitude(self) -> float: ...

    @property
    def radius_m(self) -> float: ...

    @property
    def coordinate_uncertainty_m(self) -> float: ...


@dataclass(frozen=True)
class SupportSeparation:
    """Every measured term of the conservative footprint-distance lower bound."""

    centre_distance_m: float
    target_radius_m: float
    training_radius_m: float
    target_coordinate_uncertainty_m: float
    training_coordinate_uncertainty_m: float
    lower_bound_m: float


def support_separation(
    target: GeographicSupport, training: GeographicSupport
) -> SupportSeparation:
    """Conservatively round the represented geodesic less both support extents."""
    target_radius = finite_number(target.radius_m)
    training_radius = finite_number(training.radius_m)
    target_uncertainty = finite_number(target.coordinate_uncertainty_m)
    training_uncertainty = finite_number(training.coordinate_uncertainty_m)
    if (
        min(target_radius, training_radius, target_uncertainty, training_uncertainty)
        < 0
    ):
        raise ValidationRefusal(
            "invalid_spatial_support",
            "Footprint radii and coordinate uncertainties must be nonnegative metres",
        )
    # Canonical endpoint order also makes the underlying geodesic call symmetric.
    endpoints = sorted(
        (
            (finite_number(target.latitude), finite_number(target.longitude)),
            (finite_number(training.latitude), finite_number(training.longitude)),
        )
    )
    distance = wgs84_inverse_geodesic(
        latitude_a=endpoints[0][0],
        longitude_a=endpoints[0][1],
        latitude_b=endpoints[1][0],
        longitude_b=endpoints[1][1],
    )
    represented_km = distance.distance_km_unrounded
    centre_distance = represented_km * 1000
    # The exact rational calculation encloses arithmetic after the geodesic
    # result; it does not bound error in the geodesic implementation.
    exact = Fraction.from_float(represented_km) * 1000 - sum(
        Fraction.from_float(value)
        for value in (
            target_radius,
            training_radius,
            target_uncertainty,
            training_uncertainty,
        )
    )
    if exact <= 0:
        lower = 0.0
    else:
        lower = float(exact)
        if Fraction.from_float(lower) > exact:
            lower = math.nextafter(lower, -math.inf)
    return SupportSeparation(
        centre_distance,
        target_radius,
        training_radius,
        target_uncertainty,
        training_uncertainty,
        lower,
    )


def support_distance_lower_bound_m(
    target: GeographicSupport, training: GeographicSupport
) -> float:
    """Return the same scalar buffer quantity used by the governed final evaluator."""
    return support_separation(target, training).lower_bound_m
