"""Full precision bounded-footprint separation, shared with final evaluation."""

from dataclasses import dataclass, replace
from fractions import Fraction
import math
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.spatial.support import (
    support_distance_lower_bound_m,
    support_separation,
)
from bijux_pollenomics.core.geospatial.distance import wgs84_inverse_geodesic


@dataclass(frozen=True)
class Footprint:
    latitude: float
    longitude: float
    radius_m: float = 0
    coordinate_uncertainty_m: float = 0


@pytest.mark.parametrize(
    "coordinates",
    [(0, 0, 0, 1), (57, 15, 57.1, 15.1), (0, 179.99, 0, -179.99), (89, 0, 89, 180)],
)
def test_exact_evaluator_formula_includes_both_radii_and_uncertainties(
    coordinates: tuple[float, float, float, float],
) -> None:
    a, b, c, d = coordinates
    left, right = Footprint(a, b, 13, 2), Footprint(c, d, 17, 3)
    centre = (
        wgs84_inverse_geodesic(
            latitude_a=a, longitude_a=b, latitude_b=c, longitude_b=d
        ).distance_km_unrounded
        * 1000
    )
    km = wgs84_inverse_geodesic(
        latitude_a=a, longitude_a=b, latitude_b=c, longitude_b=d
    ).distance_km_unrounded
    exact = max(Fraction(0), Fraction.from_float(km) * 1000 - 35)
    expected = float(exact)
    if Fraction.from_float(expected) > exact:
        expected = math.nextafter(expected, -math.inf)
    result = support_separation(left, right)
    assert result.centre_distance_m == centre and result.lower_bound_m == expected
    assert support_distance_lower_bound_m(left, right) == expected
    assert result.target_radius_m == 13 and result.training_radius_m == 17
    assert (
        result.target_coordinate_uncertainty_m == 2
        and result.training_coordinate_uncertainty_m == 3
    )


def test_overlapping_footprints_have_zero_lower_bound() -> None:
    assert (
        support_distance_lower_bound_m(Footprint(0, 0, 200000), Footprint(0, 1, 1)) == 0
    )


@pytest.mark.parametrize("value", [-1, True, float("nan"), float("inf"), "1"])
def test_invalid_support_measurement_is_not_coerced(value: Any) -> None:
    with pytest.raises(ValidationRefusal):
        support_separation(replace(Footprint(0, 0), radius_m=value), Footprint(0, 1))


@pytest.mark.parametrize("side", ["target", "training"])
@pytest.mark.parametrize("field", ["latitude", "longitude"])
@pytest.mark.parametrize("value", [10**400, True, float("nan"), float("inf"), "1"])
def test_invalid_coordinate_is_refused_before_geodesic(
    side: str, field: str, value: Any
) -> None:
    target, training = Footprint(0, 0), Footprint(0, 1)
    if side == "target":
        target = replace(target, **{field: value})
    else:
        training = replace(training, **{field: value})
    with pytest.raises(ValidationRefusal) as error:
        support_separation(target, training)
    assert error.value.reason_code == "invalid_number"


def test_separation_encloses_represented_residual_in_both_orders() -> None:
    left = Footprint(0.0, 0.0, 13.1, 2.2)
    right = Footprint(0.0, 1.0, 17.3, 3.4)
    forward = support_separation(left, right)
    reverse = support_separation(right, left)
    km = wgs84_inverse_geodesic(
        latitude_a=0, longitude_a=0, latitude_b=0, longitude_b=1
    ).distance_km_unrounded
    exact = Fraction.from_float(km) * 1000 - sum(
        Fraction.from_float(x) for x in (13.1, 2.2, 17.3, 3.4)
    )
    assert forward.lower_bound_m == reverse.lower_bound_m
    assert Fraction.from_float(forward.lower_bound_m) <= exact
    assert Fraction.from_float(math.nextafter(forward.lower_bound_m, math.inf)) > exact
    # Assigning the same footprint terms to the opposite owners is immaterial.
    reassigned = support_separation(
        replace(left, radius_m=17.3, coordinate_uncertainty_m=3.4),
        replace(right, radius_m=13.1, coordinate_uncertainty_m=2.2),
    )
    assert reassigned.lower_bound_m == forward.lower_bound_m
