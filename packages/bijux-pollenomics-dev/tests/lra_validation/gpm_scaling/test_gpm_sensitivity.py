"""Analytic GPM scaling and historical annulus source-consumer boundaries."""

from dataclasses import replace
from fractions import Fraction
import math

import numpy as np
import pytest

from bijux_pollenomics_dev.lra_validation.gpm_scaling.analytic import (
    point_annulus_shape,
)
from bijux_pollenomics_dev.lra_validation.gpm_scaling.historical import (
    CurveReceipt,
    Geometry,
    _digest,
    _payload,
    capture_curve,
    compare,
)
from bijux_pollenomics_lra.dispersal.kernels import gpm, gpm_values, lake_annulus_influx
from bijux_pollenomics_lra.dispersal.receiver_annulus import circular_receiver_annulus


def test_gpm_scaling_confounded_parameters_and_interior_peak() -> None:
    r = np.asarray([0.0, 1.0, 20.0, 100.0])
    fall, diffusion, nu, wind = 0.03, 0.12, 0.25, 3.0
    for scale in (0.5, 2.0, 10.0):
        left = gpm_values(scale * r, fall, diffusion, nu, wind)
        right = gpm_values(r, fall * scale ** (nu / 2), diffusion, nu, wind)
        np.testing.assert_allclose(left, right, rtol=2e-15, atol=0)
    np.testing.assert_allclose(
        gpm_values(r, fall * 2, diffusion * 2, nu, wind),
        gpm_values(r, fall, diffusion, nu, wind),
        rtol=2e-15,
    )
    np.testing.assert_allclose(
        gpm_values(r, fall * 2, diffusion, nu, wind * 2),
        gpm_values(r, fall, diffusion, nu, wind),
        rtol=2e-15,
    )
    np.testing.assert_allclose(
        gpm_values(r, fall, diffusion / 2, nu, wind * 2),
        gpm_values(r, fall, diffusion, nu, wind),
        rtol=2e-15,
    )
    shape = point_annulus_shape(10.0, 30.0, nu)
    assert shape.peak_hazard_coefficient is not None
    coefficient = shape.peak_hazard_coefficient
    peak_fall = coefficient * nu * wind * math.sqrt(math.pi) * diffusion / 4

    def response(multiplier: float) -> float:
        return float(
            gpm_values(10.0, peak_fall * multiplier, diffusion, nu, wind)
            - gpm_values(30.0, peak_fall * multiplier, diffusion, nu, wind)
        )

    assert response(1.0) > response(0.5) and response(1.0) > response(2.0)
    host = circular_receiver_annulus(
        receiver_radius_m=0.0,
        inner_radius_m=10.0,
        outer_radius_m=30.0,
        fall_speed_m_s=peak_fall,
        diffusion_coefficient=diffusion,
        turbulence_parameter=nu,
        wind_speed_m_s=wind,
    )
    assert host.factor == pytest.approx(response(1.0), rel=1e-12)
    assert host.estimated_absolute_error == 0.0  # Not a binary64 error bound.
    assert point_annulus_shape(0.0, 30.0, nu).interpretation == "monotone_to_one"
    for values in ((-1.0, 2.0, nu), (1.0, 1.0, nu), (1.0, 2.0, 0.0)):
        with pytest.raises(ValueError):
            point_annulus_shape(*values)


def test_actual_loess_and_lake_consumer_fit_represented_bound() -> None:
    geometry = Geometry(10.0, 160.0, 2.0, 300.0)
    first, second = gpm(0.03, 0.12, 0.25, 3.0), gpm(0.03, 0.12, 0.25, 4.0)
    left = capture_curve(first, geometry, label="first")
    right = capture_curve(second, geometry, label="second")
    bound = compare(left, right)
    assert bound.absolute_difference <= bound.upper_bound and bound.area > 0
    for model, exact in ((first, bound.reference), (second, bound.candidate)):
        actual = lake_annulus_influx(10.0, 160.0, model, 2.0, 300.0)
        assert actual == pytest.approx(float(exact), rel=1e-12, abs=1e-12)
    assert compare(left, left).upper_bound == 0


class Curve:
    def __init__(
        self,
        *,
        reverse: bool = False,
        outer_shift: float = 0.0,
        cutoff_shift: float = 0.0,
    ) -> None:
        self.reverse = reverse
        self.outer_shift = outer_shift
        self.cutoff_shift = cutoff_shift

    def predict(self, distance: object) -> object:
        values = np.asarray(distance, dtype=float)
        result = 0.5 + (-0.001 if self.reverse else 0.001) * values
        if values.ndim == 0:
            x = float(values)
            return float(result) + (
                self.outer_shift
                if x == 160.0
                else self.cutoff_shift
                if x == 300.0
                else 0.0
            )
        return result


def test_reversed_increments_and_separately_evaluated_endpoints() -> None:
    geometry = Geometry(10.0, 160.0, 2.0, 300.0)
    first = capture_curve(Curve(), geometry, label="first")
    reversed_curve = capture_curve(Curve(reverse=True), geometry, label="reversed")
    reversed_bound = compare(first, reversed_curve)
    assert reversed_bound.absolute_difference <= reversed_bound.upper_bound
    endpoint_curve = capture_curve(
        Curve(outer_shift=0.125, cutoff_shift=-0.25), geometry, label="endpoint"
    )
    endpoint_bound = compare(first, endpoint_curve)
    assert first.values == endpoint_curve.values
    assert (
        endpoint_bound.absolute_difference
        == endpoint_bound.upper_bound
        == endpoint_bound.area * Fraction(3, 8)
    )


def _resign(receipt: CurveReceipt) -> CurveReceipt:
    return replace(receipt, sha256=_digest(_payload(receipt)))


def test_mismatched_grid_endpoint_and_geometry_are_refused() -> None:
    geometry = Geometry(10.0, 160.0, 2.0, 300.0)
    first = capture_curve(Curve(), geometry, label="first")
    bad_grid = replace(first, radii=(first.radii[0] + 1, *first.radii[1:]))
    with pytest.raises(ValueError, match="grid or endpoint"):
        compare(first, _resign(bad_grid))
    bad_weights = replace(
        first,
        midpoint_weights=(
            first.midpoint_weights[0] + 0.25,
            *first.midpoint_weights[1:],
        ),
    )
    with pytest.raises(ValueError, match="grid or endpoint"):
        compare(first, _resign(bad_weights))
    bad_endpoint = replace(first, outer_distance=159.0)
    with pytest.raises(ValueError, match="grid or endpoint"):
        compare(first, _resign(bad_endpoint))
    alias = replace(first, geometry=replace(geometry, point_radius=10))
    with pytest.raises(ValueError, match="finite binary64 geometry"):
        compare(first, _resign(alias))
    with pytest.raises(ValueError, match="geometry"):
        compare(
            first,
            capture_curve(Curve(), replace(geometry, cutoff=301.0), label="other"),
        )
    with pytest.raises(ValueError, match="step"):
        capture_curve(Curve(), replace(geometry, step=20.0), label="bad")


def test_curve_samples_are_owned_before_later_endpoint_calls() -> None:
    class ReusedBuffer(Curve):
        def __init__(self) -> None:
            super().__init__()
            self.buffer = np.asarray([], dtype=float)

        def predict(self, distance: object) -> object:
            value = super().predict(distance)
            if np.asarray(distance).ndim:
                self.buffer = np.asarray(value)
                return self.buffer
            self.buffer[:] = 0.0
            return value

    geometry = Geometry(10.0, 160.0, 2.0, 300.0)
    expected = capture_curve(Curve(), geometry, label="expected")
    captured = capture_curve(ReusedBuffer(), geometry, label="captured")
    assert captured.values == expected.values
    assert compare(expected, captured).upper_bound == 0
    with pytest.raises(ValueError, match="grid exceeds"):
        capture_curve(Curve(), Geometry(1.0, 1e100, 1.0, 3.0), label="huge")
