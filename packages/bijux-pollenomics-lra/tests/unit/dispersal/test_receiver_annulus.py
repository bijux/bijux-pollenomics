"""Independent geometry and numerical guards for a conditional ring response."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from numpy.polynomial.legendre import leggauss
import pytest
from scipy.integrate import quad

from bijux_pollenomics_lra.dispersal.kernels import gpm_values
import bijux_pollenomics_lra.dispersal.receiver_annulus as receiver_annulus
from bijux_pollenomics_lra.dispersal.receiver_annulus import circular_receiver_annulus
from bijux_pollenomics_lra.models.errors import ValidationError


def _factor(receiver: float, inner: float, outer: float, fall: float = 0.03) -> float:
    response = circular_receiver_annulus(
        receiver_radius_m=receiver,
        inner_radius_m=inner,
        outer_radius_m=outer,
        fall_speed_m_s=fall,
        diffusion_coefficient=0.12,
        turbulence_parameter=0.25,
        wind_speed_m_s=3.0,
    )
    assert response.estimated_absolute_error >= 0
    return response.factor


def _source_area(
    receiver: float, inner: float, outer: float, fall: float, order: int
) -> float:
    """Integrate emitting area and receiving area, without angular ring fractions."""
    nodes, weights = leggauss(order)
    z = (nodes + 1) / 2
    z_weights = weights / 2
    source_radii = np.sqrt(inner**2 + (outer**2 - inner**2) * z)
    angles = math.pi * (nodes + 1)
    exponent = 0.25 / 2
    coefficient = 4 * fall / (0.25 * 3 * math.sqrt(math.pi) * 0.12)
    total = 0.0
    for area, area_weight in zip(z, z_weights, strict=True):
        offset = receiver * math.sqrt(area)
        distance = np.sqrt(
            source_radii[:, None] ** 2
            + offset**2
            - 2 * source_radii[:, None] * offset * np.cos(angles)[None, :]
        )
        planar_density = (
            coefficient
            * exponent
            * distance ** (exponent - 2)
            * np.exp(-coefficient * distance**exponent)
            / (2 * math.pi)
        )
        source_integral = (
            math.pi
            * (outer**2 - inner**2)
            * float(z_weights @ planar_density @ z_weights)
        )
        total += area_weight * source_integral
    return total


@pytest.mark.parametrize("fall", [0.003, 0.03, 0.12])
def test_point_receiver_matches_source_survival(fall: float) -> None:
    expected = float(gpm_values(81, fall, 0.12, 0.25, 3)) - float(
        gpm_values(500, fall, 0.12, 0.25, 3)
    )
    assert _factor(0, 81, 500, fall) == pytest.approx(expected, abs=1e-15)


@pytest.mark.parametrize(
    "receiver,first,middle,last",
    [(10, 11, 60, 120), (80, 81, 500, 1000), (150, 151, 300, 500)],
)
def test_land_annuli_are_positive_and_telescope(
    receiver: float, first: float, middle: float, last: float
) -> None:
    left = _factor(receiver, first, middle)
    right = _factor(receiver, middle, last)
    whole = _factor(receiver, first, last)
    assert 0 < left < 1
    assert 0 < right < 1
    assert left + right == pytest.approx(whole, abs=1e-8)


def test_exposed_english_geometry_matches_independent_derivation() -> None:
    assert _factor(80, 81, 500, 0.03) == pytest.approx(0.09730993326551013, abs=1e-8)
    assert _factor(80, 500, 1000, 0.03) == pytest.approx(0.027010985523778817, abs=1e-8)


@pytest.mark.parametrize(
    "receiver,inner,outer,fall",
    [(10, 60, 120, 0.003), (80, 130, 260, 0.03), (150, 200, 400, 0.12)],
)
def test_independent_source_area_quadrature(
    receiver: float, inner: float, outer: float, fall: float
) -> None:
    angular = _factor(receiver, inner, outer, fall)
    coarse = _source_area(receiver, inner, outer, fall, 64)
    fine = _source_area(receiver, inner, outer, fall, 128)
    assert coarse == pytest.approx(fine, abs=1e-8)
    assert angular == pytest.approx(fine, abs=1e-8)


@pytest.mark.parametrize("radius", [50.0, 500.0, 50_000.0])
def test_exponential_rim_is_resolved_or_refused(radius: float) -> None:
    # Reverse the integral: for a displacement q < R the outer circle
    # contains the entire receiver, and equal-disk overlap gives land area.
    def area_integrand(q: float) -> float:
        u = q / (2 * radius)
        land_fraction = (2 * math.asin(u) + 2 * u * math.sqrt(1 - u * u)) / math.pi
        return math.exp(-q) * land_fraction

    independent, _ = quad(area_integrand, 0, min(radius, 100), epsabs=1e-14)
    lower_bound = (1 / radius - 0.25 / radius**2) * (math.exp(-1) - math.exp(-2)) / 3
    assert independent > lower_bound
    try:
        result = circular_receiver_annulus(
            receiver_radius_m=radius,
            inner_radius_m=radius,
            outer_radius_m=2 * radius,
            fall_speed_m_s=math.sqrt(math.pi) / 2,
            diffusion_coefficient=1,
            turbulence_parameter=2,
            wind_speed_m_s=1,
        )
    except ValidationError as error:
        assert radius != 50.0
        assert "quadrature" in str(error) or "unresolved" in str(error)
    else:
        # The omitted part is at most the remaining exponential survival.
        assert result.factor > lower_bound
        assert result.factor == pytest.approx(
            independent, abs=1e-9 + math.exp(-min(radius, 100))
        )


def test_unrepresentable_receiver_rim_is_refused() -> None:
    with pytest.raises(ValidationError, match="boundary layer is unresolved"):
        circular_receiver_annulus(
            receiver_radius_m=1e30,
            inner_radius_m=1e30,
            outer_radius_m=2e30,
            fall_speed_m_s=math.sqrt(math.pi) / 2,
            diffusion_coefficient=1,
            turbulence_parameter=2,
            wind_speed_m_s=1,
        )


def test_nonunit_gpm_exponent_matches_independent_rim_area() -> None:
    radius = 50_000.0

    def area_integrand(q: float) -> float:
        distance = q * q
        u = distance / (2 * radius)
        return (
            math.exp(-q) * (2 * math.asin(u) + 2 * u * math.sqrt(1 - u * u)) / math.pi
        )

    independent, _ = quad(area_integrand, 0, 100, epsabs=1e-14)
    lower_bound = (
        (1 / radius - 0.25 / radius**2) * (math.exp(-1) - math.exp(-math.sqrt(2))) / 3
    )
    response = circular_receiver_annulus(
        receiver_radius_m=radius,
        inner_radius_m=radius,
        outer_radius_m=2 * radius,
        fall_speed_m_s=math.sqrt(math.pi) / 4,
        diffusion_coefficient=1,
        turbulence_parameter=1,
        wind_speed_m_s=1,
    )
    assert response.factor > lower_bound
    assert response.factor == pytest.approx(independent, abs=1e-9 + math.exp(-100))


def test_underflowed_characteristic_displacement_is_refused() -> None:
    with pytest.raises(ValidationError, match="boundary layer is unresolved"):
        circular_receiver_annulus(
            receiver_radius_m=1e-100,
            inner_radius_m=1e-100,
            outer_radius_m=2e-100,
            fall_speed_m_s=1e100 * 0.5 * math.sqrt(math.pi) / 4,
            diffusion_coefficient=1,
            turbulence_parameter=0.5,
            wind_speed_m_s=1,
        )


def test_heuristic_error_cannot_hide_a_violated_event_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(receiver_annulus, "quad", lambda *args, **kwargs: (0.0, 1.0))
    with pytest.raises(ValidationError, match="boundary layer is unresolved"):
        circular_receiver_annulus(
            receiver_radius_m=50_000,
            inner_radius_m=50_000,
            outer_radius_m=100_000,
            fall_speed_m_s=math.sqrt(math.pi) / 2,
            diffusion_coefficient=1,
            turbulence_parameter=2,
            wind_speed_m_s=1,
        )


def test_overflowing_receiver_distance_is_refused() -> None:
    with pytest.raises(ValidationError):
        circular_receiver_annulus(
            receiver_radius_m=1e308,
            inner_radius_m=1e308,
            outer_radius_m=1.7e308,
            fall_speed_m_s=math.sqrt(math.pi) / 2,
            diffusion_coefficient=1,
            turbulence_parameter=2,
            wind_speed_m_s=1,
        )


@pytest.mark.parametrize("outer", [500.0, 81.00000001])
def test_receiver_quadrature_does_not_sample_the_zero_offset_endpoint(
    monkeypatch: pytest.MonkeyPatch, outer: float
) -> None:
    points: list[float] = []
    first_call = True

    def observe(function: Any, lower: float, upper: float, **kwargs: Any) -> Any:
        nonlocal first_call
        if first_call:
            first_call = False

            def observed(z: float) -> float:
                points.append(z)
                return float(function(z))

            return quad(observed, lower, upper, **kwargs)
        return quad(function, lower, upper, **kwargs)

    monkeypatch.setattr(receiver_annulus, "quad", observe)
    assert _factor(80, 81, outer) > 0
    assert points and min(points) > 0


@pytest.mark.parametrize(
    "receiver,inner,outer",
    [(-1, 1, 2), (80, 79, 500), (80, 80, 80), (80, 500, float("inf"))],
)
def test_invalid_receiver_geometry_refused(
    receiver: float, inner: float, outer: float
) -> None:
    with pytest.raises(ValidationError):
        _factor(receiver, inner, outer)


def test_invalid_numerical_budget_refused() -> None:
    with pytest.raises(ValidationError, match="quadrature_limit"):
        circular_receiver_annulus(
            receiver_radius_m=80,
            inner_radius_m=81,
            outer_radius_m=500,
            fall_speed_m_s=0.03,
            diffusion_coefficient=0.12,
            turbulence_parameter=0.25,
            wind_speed_m_s=3,
            quadrature_limit=1,
        )


def _decimal_point_response(inner: float, outer: float, fall: float) -> float:
    """Independent integral of the radial survival law using exact float inputs."""
    from decimal import Decimal, localcontext

    with localcontext() as context:
        context.prec = 160
        coefficient = (4 * Decimal.from_float(fall)) / (
            Decimal.from_float(0.25)
            * Decimal.from_float(3.0)
            * Decimal.from_float(math.sqrt(math.pi))
            * Decimal.from_float(0.12)
        )
        exponent = Decimal(1) / 8
        left = coefficient * context.power(Decimal.from_float(inner), exponent)
        right = coefficient * context.power(Decimal.from_float(outer), exponent)
        return float(context.exp(-left) - context.exp(-right))


@pytest.mark.parametrize("inner", [1.0, 10.0, 100.0, 1000.0, 10000.0])
@pytest.mark.parametrize("width_ulps", [1, 2, 4, 8, 16])
def test_point_annulus_preserves_positive_survival_difference(
    inner: float, width_ulps: int
) -> None:
    outer = inner
    for _ in range(width_ulps):
        outer = math.nextafter(outer, math.inf)
    actual = _factor(0.0, inner, outer, 0.035)
    expected = _decimal_point_response(inner, outer, 0.035)
    assert expected > 0.0
    assert actual == pytest.approx(expected, rel=2e-14, abs=0.0)


@pytest.mark.parametrize("fall", [0.003, 0.03, 0.12])
@pytest.mark.parametrize("inner,outer", [(0.0, 81.0), (1.0, 500.0), (81.0, 500.0)])
def test_ordinary_point_annulus_agrees_with_source_law(
    fall: float, inner: float, outer: float
) -> None:
    expected = _decimal_point_response(inner, outer, fall)
    assert expected > 0.0
    assert _factor(0.0, inner, outer, fall) == pytest.approx(expected, rel=3e-14, abs=0)


def test_neighbouring_point_annuli_remain_ordered_across_rounded_subtraction() -> None:
    inner = 200.0
    outer = inner
    responses = []
    for _ in range(32):
        outer = math.nextafter(outer, math.inf)
        value = _factor(0.0, inner, outer, 0.02)
        expected = _decimal_point_response(inner, outer, 0.02)
        assert value == pytest.approx(expected, rel=3e-14, abs=0)
        responses.append(value)
    assert all(
        0 < left <= right for left, right in zip(responses, responses[1:], strict=False)
    )
    assert responses[11] == pytest.approx(7.838807616415467e-17, rel=3e-14)
    assert responses[12] == pytest.approx(8.492041584450089e-17, rel=3e-14)


def test_point_annulus_additivity_for_thin_and_wide_intervals() -> None:
    inner = 200.0
    middle = inner
    for _ in range(13):
        middle = math.nextafter(middle, math.inf)
    outer = middle
    for _ in range(17):
        outer = math.nextafter(outer, math.inf)
    for left, mid, right in ((inner, middle, outer), (0.0, 81.0, 500.0)):
        full = _factor(0.0, left, right, 0.02)
        parts = _factor(0.0, left, mid, 0.02) + _factor(0.0, mid, right, 0.02)
        assert full == pytest.approx(parts, rel=3e-14, abs=0)


def test_point_annulus_extreme_tail_is_bounded_or_refused() -> None:
    arguments: dict[str, Any] = {
        "receiver_radius_m": 0.0,
        "fall_speed_m_s": 0.035,
        "diffusion_coefficient": 0.12,
        "turbulence_parameter": 200.0,
        "wind_speed_m_s": 3.0,
    }
    with np.errstate(over="ignore"):
        resolved = circular_receiver_annulus(
            inner_radius_m=0.0, outer_radius_m=1e308, **arguments
        )
        assert resolved.factor == 1.0
        with pytest.raises(ValidationError, match="numerically unresolved"):
            circular_receiver_annulus(
                inner_radius_m=1e308,
                outer_radius_m=math.nextafter(1e308, math.inf),
                **arguments,
            )
        with pytest.raises(ValidationError, match="numerically unresolved"):
            _factor(0.0, 1e200, math.nextafter(1e200, math.inf), 0.02)


@pytest.mark.parametrize("fall", [1e-8, 1e-14])
@pytest.mark.parametrize("inner", [1.0, 100.0, 10000.0])
@pytest.mark.parametrize("width_ulps", [1, 2, 16])
def test_point_cancellation_uses_parameter_law(
    fall: float, inner: float, width_ulps: int
) -> None:
    outer = inner
    for _ in range(width_ulps):
        outer = math.nextafter(outer, math.inf)
    ordinary = float(gpm_values(inner, fall, 0.12, 0.25, 3.0)) - float(
        gpm_values(outer, fall, 0.12, 0.25, 3.0)
    )
    assert ordinary == 0.0
    expected = _decimal_point_response(inner, outer, fall)
    assert expected > 0.0
    assert _factor(0.0, inner, outer, fall) == pytest.approx(
        expected, rel=3e-14, abs=0.0
    )


def test_point_cancellation_with_overflowing_radius_ratio() -> None:
    """An infinite ratio must not turn a tiny exponent into order-one mass."""
    from decimal import Decimal, localcontext

    inner, outer, fall, turbulence = math.ulp(0.0), 1e308, 1e-310, 2e-308
    assert math.isinf((outer - inner) / inner)
    assert float(gpm_values(inner, fall, 0.12, turbulence, 3.0)) == float(
        gpm_values(outer, fall, 0.12, turbulence, 3.0)
    )
    with localcontext() as context:
        context.prec = 420
        coefficient = (4 * Decimal.from_float(fall)) / (
            Decimal.from_float(turbulence)
            * Decimal.from_float(3.0)
            * Decimal.from_float(math.sqrt(math.pi))
            * Decimal.from_float(0.12)
        )
        exponent = Decimal.from_float(turbulence) / 2
        left = coefficient * context.power(Decimal.from_float(inner), exponent)
        right = coefficient * context.power(Decimal.from_float(outer), exponent)
        expected = float(context.exp(-left) - context.exp(-right))
    actual = circular_receiver_annulus(
        receiver_radius_m=0.0,
        inner_radius_m=inner,
        outer_radius_m=outer,
        fall_speed_m_s=fall,
        diffusion_coefficient=0.12,
        turbulence_parameter=turbulence,
        wind_speed_m_s=3.0,
    )
    assert 0.0 < expected < 1e-300
    assert actual.factor == pytest.approx(expected, rel=3e-14, abs=0.0)
    assert actual.estimated_absolute_error == 0.0


def test_point_cancellation_with_underflowing_inner_power() -> None:
    """The outer hazard remains representable when the inner power underflows."""
    from decimal import Decimal, localcontext

    inner, outer, fall, turbulence = math.ulp(0.0), 1e-3, 0.035, 200.0
    assert inner ** (turbulence / 2) == 0.0
    assert float(gpm_values(inner, fall, 0.12, turbulence, 3.0)) == float(
        gpm_values(outer, fall, 0.12, turbulence, 3.0)
    )
    with localcontext() as context:
        context.prec = 420
        coefficient = (4 * Decimal.from_float(fall)) / (
            Decimal.from_float(turbulence)
            * Decimal.from_float(3.0)
            * Decimal.from_float(math.sqrt(math.pi))
            * Decimal.from_float(0.12)
        )
        exponent = Decimal.from_float(turbulence) / 2
        left = coefficient * context.power(Decimal.from_float(inner), exponent)
        right = coefficient * context.power(Decimal.from_float(outer), exponent)
        expected = float(context.exp(-left) - context.exp(-right))
    actual = circular_receiver_annulus(
        receiver_radius_m=0.0,
        inner_radius_m=inner,
        outer_radius_m=outer,
        fall_speed_m_s=fall,
        diffusion_coefficient=0.12,
        turbulence_parameter=turbulence,
        wind_speed_m_s=3.0,
    ).factor
    assert expected > 0.0
    assert actual == pytest.approx(expected, rel=3e-14, abs=0.0)


def test_disk_direct_coefficient_respects_radial_bounds() -> None:
    from bijux_pollenomics_lra.dispersal.two_anchor_receiver import (
        two_anchor_circular_receiver_annulus,
    )

    # The survival rounded at one metre gives a different coefficient here.
    # The concentric limits follow from triangle inequality, not quadrature error.
    fall, diffusion, turbulence, wind = 4e-16, 0.12, 10.0, 3.0
    coefficient = 4 * fall / (turbulence * wind * math.sqrt(math.pi) * diffusion)
    inner, outer, receiver = 1000.0, 1100.0, 1.0
    kw = {
        "receiver_radius_m": receiver,
        "inner_radius_m": inner,
        "outer_radius_m": outer,
        "fall_speed_m_s": fall,
        "diffusion_coefficient": diffusion,
        "turbulence_parameter": turbulence,
        "wind_speed_m_s": wind,
    }
    lower = math.exp(-coefficient * (inner + receiver) ** 5) - math.exp(
        -coefficient * (outer - receiver) ** 5
    )
    upper = math.exp(-coefficient * (inner - receiver) ** 5) - math.exp(
        -coefficient * (outer + receiver) ** 5
    )
    disk = circular_receiver_annulus(**kw)
    anchored = two_anchor_circular_receiver_annulus(
        first_anchor_xy_m=(30, 20), second_anchor_xy_m=(-200, 80), **kw
    )
    assert lower < disk.factor < upper
    assert lower < anchored.homogeneous_factor < upper
    assert sum(anchored.anchor_factors) == pytest.approx(disk.factor, abs=1e-9)


def test_disk_refuses_unresolved_coefficient_scaling() -> None:
    for fall in (1e308, 5e-324):
        with pytest.raises(
            ValidationError, match="coefficient is numerically unresolved"
        ):
            circular_receiver_annulus(
                receiver_radius_m=1.0,
                inner_radius_m=10.0,
                outer_radius_m=20.0,
                fall_speed_m_s=fall,
                diffusion_coefficient=0.12,
                turbulence_parameter=0.25,
                wind_speed_m_s=3.0,
            )
