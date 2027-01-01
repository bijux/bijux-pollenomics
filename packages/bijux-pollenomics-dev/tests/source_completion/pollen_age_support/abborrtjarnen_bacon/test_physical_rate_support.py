"""Check the exact section chart against the maintained physical-age consumer."""

from fractions import Fraction as Q
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.physical_rate_support import (
    innovations_to_rates,
    integrate,
    rates_to_innovations,
    retained_geometry,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.posterior import (
    physical_ages,
)

ROOT = Path(__file__).resolve().parents[6]


def test_two_section_chart_and_depth_support() -> None:
    innovations = (Q(2), Q(6))
    depths = (Q(0), Q(5), Q(6), Q(10))
    rates = innovations_to_rates(innovations, Q(1, 2))
    assert rates == (Q(4), Q(6))
    assert rates_to_innovations(rates, Q(1, 2)) == innovations
    assert integrate(Q(10), rates, Q(0), Q(5), depths) == tuple(
        map(Q, (10, 30, 36, 60))
    )
    assert integrate(Q(10), innovations, Q(0), Q(5), depths) == tuple(
        map(Q, (10, 20, 26, 50))
    )
    assert innovations_to_rates(innovations, Q(1, 4)) == (Q(3), Q(6))
    with pytest.raises(ValueError, match="positive innovation cone"):
        rates_to_innovations(rates, Q(3, 4))
    for depth in (Q(-1, 100), Q(1001, 100)):
        with pytest.raises(ValueError, match="outside"):
            integrate(Q(10), rates, Q(0), Q(5), (depth,))
    with pytest.raises(ValueError, match="strictly"):
        innovations_to_rates(innovations, Q(1))


def test_geometry_replay_and_memory_nonidentifiability() -> None:
    geometry = retained_geometry(ROOT)
    top, bottom, width = (
        geometry.depth_top_cm,
        geometry.depth_bottom_cm,
        geometry.section_width_cm,
    )
    assert (top, bottom, width, geometry.sections) == (Q(648), Q(903), Q(5), 51)
    ages0 = Q(-2)
    rates = tuple(Q(6) - Q(i, 20) for i in range(geometry.sections))
    knots = tuple(top + i * width for i in range(geometry.sections + 1))
    depths = (*knots, (knots[-2] + knots[-1]) / 2)
    expected = integrate(ages0, rates, top, width, depths)
    # The top age and successive section differences identify every physical rate.
    assert expected[0] == ages0
    assert (
        tuple(
            (b - a) / width for a, b in zip(expected[:51], expected[1:52], strict=True)
        )
        == rates
    )
    assert all(a < b for a, b in zip(expected[:51], expected[1:52], strict=True))
    memories = (Q(1, 4), Q(1, 2))
    rows = []
    for memory in memories:
        innovations = rates_to_innovations(rates, memory)
        assert innovations_to_rates(innovations, memory) == rates
        rows.append((ages0, *innovations, memory))
    assert rows[0][1:-2] != rows[1][1:-2]
    assert rows[0][-2] == rows[1][-2] == rates[-1]
    observed = physical_ages(
        np.array(rows, dtype=float),
        np.array(depths, dtype=float),
        float(top),
        float(width),
    )
    np.testing.assert_allclose(
        observed, np.tile(np.array(expected, dtype=float), (2, 1)), rtol=0, atol=1e-10
    )


def test_exact_rate_chart_refuses_binary_floats_and_boolean_values() -> None:
    import pytest

    with pytest.raises(ValueError):
        innovations_to_rates((Q(2), Q(3)), 0.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        innovations_to_rates((Q(2), 3.0), Q(1, 2))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        rates_to_innovations((Q(2), True), Q(1, 2))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        integrate(Q(0), (Q(1),), Q(0), Q(1), (0.5,))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        integrate(float("nan"), (Q(1),), Q(0), Q(1), (Q(1),))  # type: ignore[arg-type]


def test_exact_integer_inputs_remain_supported() -> None:
    rates = innovations_to_rates((2, 4), Q(1, 2))
    assert rates == (Q(3), Q(4))
    assert all(type(rate) is Q for rate in rates)
    assert rates_to_innovations((3, 4), Q(1, 2)) == (Q(2), Q(4))
    assert integrate(10, (3, 4), 0, 5, (0, 5, 10)) == (Q(10), Q(25), Q(45))
