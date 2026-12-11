"""GPM narrow intervals keep representable deposition mass."""

from decimal import Decimal, localcontext

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.dispersal.kernels import (
    DispersalFactorK,
    dispersal_factor,
    gpm_values,
)
from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love


def reference(
    radius: float, cutoff: float, speed: float, method: str, wind: float = 3.0
) -> float:
    diffusion, turbulence = (0.12, 0.25) if method == "gpm neutral" else (0.21, 0.2)
    with localcontext() as context:
        context.prec = 100
        r, c, v, d, n, u = map(
            Decimal.from_float, (radius, cutoff, speed, diffusion, turbulence, wind)
        )
        pi = Decimal(
            "3.141592653589793238462643383279502884197169399375105820974944592307816406286209"
        )
        coefficient = 4 * v / (n * u * pi.sqrt() * d)

        def survival(x: Decimal) -> Decimal:
            return (-coefficient * ((n / 2) * x.ln()).exp()).exp() if x else Decimal(1)

        return float(survival(r) - survival(c))


@pytest.mark.parametrize("method", ["gpm neutral", "gpm unstable"])
@pytest.mark.parametrize("radius", [1e-200, 0.1, 10.0, 100.0, 100_000.0])
@pytest.mark.parametrize("direction", [-1, 1])
def test_adjacent_finite_bounds_recover_representable_interval(
    method: str, radius: float, direction: int
) -> None:
    cutoff = float(np.nextafter(radius, np.inf if direction > 0 else 0.0))
    expected = reference(radius, cutoff, 0.01, method)
    assert expected != 0
    actual = dispersal_factor(0.01, "peatland", radius, method, cutoff)
    assert actual == pytest.approx(expected, rel=2e-13, abs=0)
    assert DispersalFactorK(0.01, "peatland", radius, method, cutoff) == actual


@pytest.mark.parametrize(
    "method,dc,turbulence", [("gpm neutral", 0.12, 0.25), ("gpm unstable", 0.21, 0.2)]
)
def test_equal_ordinary_and_large_cutoff_keep_source_semantics(
    method: str, dc: float, turbulence: float
) -> None:
    assert dispersal_factor(0.03, "peatland", 100.0, method, 100.0) == 0
    assert dispersal_factor(0.03, "peatland", 100.0, method, 100_000.0) == gpm_values(
        100.0, 0.03, dc, turbulence, 3.0
    ) - gpm_values(100_000.0, 0.03, dc, turbulence, 3.0)
    assert dispersal_factor(
        0.03, "peatland", 100.0, method, 1_000_000.0001
    ) == gpm_values(100.0, 0.03, dc, turbulence, 3.0)


def test_narrow_geometry_stays_finite_in_public_love() -> None:
    local, regional, params, _ = load_love_example()
    local, regional = local.iloc[:, :3].copy(), regional.iloc[:, :3].copy()
    ppe = params["ppes"].iloc[:2].copy()
    ppe["fallspeed"] = [0.01, 0.03]
    rings = pd.DataFrame(
        {"inner": [75.0], "outer": [100.00000000000004], "mean": [90.0]}
    )
    regional_draws = np.array([[0.5, 0.5], [0.5, 0.5], [1.0, 1e-305]])
    ppe_draws = np.broadcast_to(ppe["ppe"].to_numpy(), (3, 1, 2)).copy()
    ppe_draws[1, 0, 0] *= 1 + 1e-14
    config = LoveConfig(
        "analytical",
        "lake",
        100,
        100.0,
        1,
        distance_weighting="gpm neutral",
        repeats=3,
        stochastic=False,
        retain_samples=True,
        analytical_cover_policy="source-raw",
    )
    with np.errstate(all="ignore"):
        result = run_love(
            local,
            regional,
            ppe,
            rings,
            config,
            regional_cover_draws=regional_draws,
            local_ppe_draws=ppe_draws,
        )
    assert result.auxiliary["Kloc"].iloc[0, 0] > 0
    assert np.isfinite(result.samples["cover"]).all()


def test_cancellation_threshold_corrects_close_and_preserves_ordinary() -> None:
    inner = gpm_values(100.0, 0.01, 0.12, 0.25, 3.0)
    close = 100.0 + 1e-12
    ordinary = 101.0
    close_raw = inner - gpm_values(close, 0.01, 0.12, 0.25, 3.0)
    ordinary_raw = inner - gpm_values(ordinary, 0.01, 0.12, 0.25, 3.0)
    close_value = dispersal_factor(0.01, "peatland", 100.0, "gpm neutral", close)
    ordinary_value = dispersal_factor(0.01, "peatland", 100.0, "gpm neutral", ordinary)
    assert close_raw != 0 and close_value != close_raw
    assert close_value == pytest.approx(
        reference(100.0, close, 0.01, "gpm neutral"), rel=2e-13
    )
    assert ordinary_value == ordinary_raw
    reverse = dispersal_factor(0.01, "peatland", close, "gpm neutral", 100.0)
    assert reverse == -close_value


@pytest.mark.parametrize("method", ["gpm neutral", "gpm unstable"])
def test_zero_diameter_and_cutoff_boundary(method: str) -> None:
    smallest = float(np.nextafter(0.0, 1.0))
    assert dispersal_factor(0.01, "peatland", 0.0, method, smallest) == pytest.approx(
        reference(0.0, smallest, 0.01, method), rel=2e-13, abs=0
    )
    below = float(np.nextafter(1e6, 0.0))
    expected = reference(below, 1e6, 0.01, method)
    assert dispersal_factor(0.01, "peatland", below, method, 1e6) == pytest.approx(
        expected, rel=2e-13, abs=0
    )
    above = float(np.nextafter(1e6, np.inf))
    diff, turb = (0.12, 0.25) if method == "gpm neutral" else (0.21, 0.2)
    assert dispersal_factor(0.01, "peatland", 1e6, method, above) == gpm_values(
        1e6, 0.01, diff, turb, 3.0
    )


def test_extreme_wind_and_speed_preserve_underflow_and_finite_case() -> None:
    radius, cutoff = 100.0, float(np.nextafter(100.0, np.inf))
    with np.errstate(all="ignore"):
        unresolved = dispersal_factor(
            1e-300, "peatland", radius, "gpm neutral", cutoff, 1e300
        )
        finite = dispersal_factor(
            1e-300, "peatland", radius, "gpm neutral", cutoff, 1e-300
        )
    assert unresolved == 0.0
    assert finite == pytest.approx(
        reference(radius, cutoff, 1e-300, "gpm neutral", 1e-300), rel=2e-13, abs=0
    )


def test_nonzero_source_cancellation_recovers_reviewed_counterexample() -> None:
    radius = 104126.595195079
    cutoff = 104126.5951950793
    speed = 0.13835498626497533
    source = gpm_values(radius, speed, 0.21, 0.2, 3.0) - gpm_values(
        cutoff, speed, 0.21, 0.2, 3.0
    )
    expected = reference(radius, cutoff, speed, "gpm unstable")
    actual = dispersal_factor(speed, "peatland", radius, "gpm unstable", cutoff)
    assert abs(source / expected - 1) > 0.5
    assert actual == pytest.approx(expected, rel=2e-13, abs=0)
    assert (
        dispersal_factor(speed, "peatland", cutoff, "gpm unstable", radius) == -actual
    )


@pytest.mark.parametrize(
    "speed,gap,near_radius,near_survival",
    [(1.0, 0.009, True, False), (0.15, 0.011, False, True), (0.15, 0.02, False, False)],
)
def test_each_recovery_selector_and_well_separated_boundary(
    speed: float, gap: float, near_radius: bool, near_survival: bool
) -> None:
    radius, cutoff = 100.0, 100.0 + gap
    inner = float(gpm_values(radius, speed, 0.12, 0.25, 3.0))
    outer = float(gpm_values(cutoff, speed, 0.12, 0.25, 3.0))
    raw = inner - outer
    assert (abs(radius - cutoff) <= 1e-4 * max(radius, cutoff)) is near_radius
    assert (abs(raw) <= 1e-4 * max(inner, outer)) is near_survival
    value = dispersal_factor(speed, "peatland", radius, "gpm neutral", cutoff)
    if near_radius or near_survival:
        assert value == pytest.approx(
            reference(radius, cutoff, speed, "gpm neutral"), rel=2e-13, abs=0
        )
    else:
        assert value == raw
    reverse = dispersal_factor(speed, "peatland", cutoff, "gpm neutral", radius)
    assert reverse == -value
