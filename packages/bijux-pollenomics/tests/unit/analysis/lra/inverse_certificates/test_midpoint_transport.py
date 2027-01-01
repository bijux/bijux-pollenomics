from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.midpoint_transport import (
    midpoint_deposition,
    smooth_error_bound,
)


def test_quadratic_midpoint_bound_is_exact() -> None:
    for n in (1, 2, 4, 16):
        assert Q(1, 3) - midpoint_deposition(n, "smooth") == smooth_error_bound(n)


def test_jump_is_outside_smooth_certificate() -> None:
    for n in (1, 4, 7, 10):
        error = midpoint_deposition(n, "step") - Q(2, 3)
        assert error == Q(1, 3 * n)
        assert error > smooth_error_bound(n)


def test_invalid_inputs_refused() -> None:
    with pytest.raises(ValueError):
        midpoint_deposition(0, "smooth")
    with pytest.raises(ValueError):
        midpoint_deposition(True, "step")
    with pytest.raises(ValueError):
        smooth_error_bound(100_001)
