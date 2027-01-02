"""Exact sensitivity controls for a declared synthetic cover contrast."""

from fractions import Fraction

Q = Fraction


def national_change(calibration_delta: Q, observation_delta: Q) -> Q:
    """Return new-minus-old cover under the declared bounded joint model."""
    if (
        type(calibration_delta) is not Q
        or type(observation_delta) is not Q
        or abs(calibration_delta) > 1
        or abs(observation_delta) > 1
    ):
        raise ValueError("exact perturbations within the supported domain required")
    return (1 - calibration_delta**2 - observation_delta**2) / 2


def radius_bounds(radius: Q) -> tuple[Q, Q]:
    """Return sharp change extrema over the closed relative sup-norm ball."""
    if type(radius) is not Q or not 0 <= radius <= 1:
        raise ValueError("an exact supported radius in [0, 1] is required")
    return national_change(radius, radius), national_change(Q(0), Q(0))


def local_regional_margin(calibration_delta: Q) -> Q:
    """Return the paired contrast under one shared calibration perturbation."""
    return national_change(calibration_delta, Q(0))


def transport_response(relative_departure: Q) -> Q:
    """Integrate the declared one-kilometre kernel against unit input."""
    if type(relative_departure) is not Q or not 0 <= relative_departure <= Q(5, 4):
        raise ValueError(
            "exact relative departure within the supported domain required"
        )
    return 1 + relative_departure / 2


def physical_change(relative_departure: Q) -> Q:
    """Return the coupled cover contrast for this explicit transport family."""
    response = transport_response(relative_departure)
    represented_norm = 2 * (response - 1)
    return (1 - represented_norm**2) / 2


def scientific_metric(
    ppe_units: Q, observation_fraction: Q, chronology_years: Q, geometry_km: Q
) -> Q:
    """Return a four-axis scaled sup metric for this declared synthetic problem."""
    if any(
        type(v) is not Q
        for v in (ppe_units, observation_fraction, chronology_years, geometry_km)
    ):
        raise ValueError("exact perturbations and declared units are required")
    return max(
        abs(ppe_units),
        abs(observation_fraction),
        abs(chronology_years) / 100,
        abs(geometry_km),
    )


def supported_change(
    ppe_units: Q, observation_fraction: Q, chronology_years: Q, geometry_km: Q
) -> Q:
    """Evaluate only states satisfying the explicit fixed-time and geometry constraints."""
    scientific_metric(ppe_units, observation_fraction, chronology_years, geometry_km)
    if chronology_years != 0 or geometry_km != 0:
        raise ValueError("chronology and geometry are fixed by this synthetic family")
    return national_change(ppe_units, observation_fraction)
