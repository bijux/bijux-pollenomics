"""Exact transport profiles and finite-depth identification controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.sediment_transport import profile


def test_no_diffusion_has_exact_independent_upwind_solution() -> None:
    assert profile((F(1), F(2)), F(0), 0, F(1), F(1)) == (F(1, 2), F(1, 6))
    assert profile((F(1), F(2)), F(0), 3, F(1), F(1)) == (F(1, 2), F(1, 6))


def test_diffusive_flux_balance_and_parameter_refusal() -> None:
    values = profile((F(1), F(1)), F(1), 3, F(1), F(1))
    a, b = values
    assert (1 - a) + (1 - a) + (b - a) - a == 0
    assert (a - b) + (a - b) + (0 - b) - b == 0
    with pytest.raises(ValueError):
        profile((F(1),), F(-1), 1, F(1), F(1))


def test_exhaustive_depth_identification_and_noisy_ambiguity() -> None:
    from bijux_pollenomics.analysis.chronology.sediment_transport import (
        compatible_depths,
    )

    prediction = profile((F(1), F(1)), F(1), 2, F(1), F(1))
    args = ((F(1), F(1)), F(1), (0, 1, 2, 3), F(1), F(1), (0, 1), prediction)
    assert compatible_depths(*args, F(0)) == (2,)
    assert len(compatible_depths(*args, F(1))) == 4
    assert compatible_depths(
        (F(1), F(1)), F(0), (0, 1, 2, 3), F(1), F(1), (0,), (F(1, 2),), F(0)
    ) == (0, 1, 2, 3)
    assert (
        compatible_depths(
            (F(1), F(1)), F(1), (0, 1, 2, 3), F(1), F(1), (0,), (F(20),), F(0)
        )
        == ()
    )


def test_piecewise_velocity_conserves_shared_interface_flux() -> None:
    velocities = (F(1, 2), F(1))
    surface, diffusion, decay = F(7, 9), F(1, 2), F(1)
    first, second = profile(velocities, diffusion, 3, decay, surface)
    interface_flux = velocities[0] * first + diffusion * (first - second)
    surface_flux = velocities[0] * surface + diffusion * (surface - first)
    bottom_flux = velocities[1] * second + diffusion * second
    assert surface_flux - interface_flux == decay * first
    assert interface_flux - bottom_flux == decay * second
    assert surface_flux - bottom_flux == decay * (first + second)
