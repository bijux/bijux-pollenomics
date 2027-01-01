"""Exact synthetic checks for radial integrability and one capped kernel."""

from fractions import Fraction as F
import math
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.radial_kernel_limits import (
    cap_error_expression,
    inverse_cube_annulus_over_pi,
    inverse_square_annulus_log_ratio,
    unit_disk_integral_over_pi,
)


def test_pure_power_law_has_exact_integrability_threshold() -> None:
    assert unit_disk_integral_over_pi(F(-1)) == F(2, 3)
    assert unit_disk_integral_over_pi(F(0)) == F(1)
    assert unit_disk_integral_over_pi(F(1)) == F(2)
    assert unit_disk_integral_over_pi(F(199, 100)) == F(200)
    for alpha in (F(2), F(3)):
        with pytest.raises(ValueError, match="not locally integrable"):
            unit_disk_integral_over_pi(alpha)
    assert inverse_square_annulus_log_ratio(F(1, 4), F(1)) == 4
    assert inverse_square_annulus_log_ratio(F(1, 8), F(1)) == 8
    # Halving the inner radius increases the alpha=2 integral by 2*pi*log(2).
    assert inverse_cube_annulus_over_pi(F(1, 4), F(1)) == 6
    assert inverse_cube_annulus_over_pi(F(1, 8), F(1)) == 14


def test_cap_error_is_exact_for_constant_bounded_source_at_alpha_one() -> None:
    coefficient, epsilon, power = cap_error_expression(
        alpha=F(1), epsilon=F(1, 4), radius=F(1), source_bound=F(1)
    )
    assert (coefficient, epsilon, power) == (F(1), F(1, 4), F(1))
    # Pure mass is 2*pi; the capped mass is 7*pi/4, giving error pi/4.
    assert unit_disk_integral_over_pi(F(1)) - F(7, 4) == coefficient * epsilon


def test_fractional_exponent_retains_symbolic_power_without_rounding() -> None:
    assert cap_error_expression(
        alpha=F(3, 2), epsilon=F(1, 4), radius=F(2), source_bound=F(2)
    ) == (F(6), F(1, 4), F(1, 2))
    # Here sqrt(1/4)=1/2, hence the exact bound is 3*pi.
    assert F(6) * F(1, 2) == 3
    assert (
        cap_error_expression(
            alpha=F(0), epsilon=F(1, 4), radius=F(1), source_bound=F(3)
        )[0]
        == 0
    )


@pytest.mark.parametrize(
    ("alpha", "epsilon", "radius", "bound"),
    [
        (F(2), F(1, 4), F(1), F(1)),
        (F(-1), F(1, 4), F(1), F(1)),
        (F(1), F(0), F(1), F(1)),
        (F(1), F(2), F(1), F(1)),
        (F(1), F(1, 4), F(1), F(-1)),
        (1.0, F(1, 4), F(1), F(1)),
    ],
)
def test_cap_refuses_unsupported_domains(
    alpha: Any, epsilon: Any, radius: Any, bound: Any
) -> None:
    with pytest.raises(ValueError):
        cap_error_expression(
            alpha=alpha, epsilon=epsilon, radius=radius, source_bound=bound
        )


def test_maintained_receiver_uses_gpm_survival_and_positive_loess_domain() -> None:
    from bijux_pollenomics_lra.dispersal.kernels import gpm_values, one_over_d_model
    from bijux_pollenomics_lra.dispersal.receiver_annulus import (
        circular_receiver_annulus,
    )

    assert gpm_values(0, 0.03, 0.12, 0.25, 3.0) == 1.0
    response = circular_receiver_annulus(
        receiver_radius_m=0,
        inner_radius_m=0,
        outer_radius_m=100,
        fall_speed_m_s=0.03,
        diffusion_coefficient=0.12,
        turbulence_parameter=0.25,
        wind_speed_m_s=3.0,
    )
    assert 0 < response.factor <= 1
    experimental = one_over_d_model()
    assert experimental.domain[0] == 1.0
    assert math.isnan(experimental.predict(0))
