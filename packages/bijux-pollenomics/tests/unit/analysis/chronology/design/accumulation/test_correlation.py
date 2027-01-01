"""Correlation-length information under one explicitly stated control law."""

from fractions import Fraction as Q
from math import log

import pytest

from bijux_pollenomics.analysis.chronology.design.accumulation.correlation import (
    correlation_information,
    length_information,
)


def test_exact_two_control_information_with_shared_error() -> None:
    # a=2, b=1: half of (1/3² + 1/1²) = 5/9.
    assert correlation_information(Q(1, 2), Q(1, 2), Q(1, 2)) == Q(5, 9)
    length = 1.0 / log(2.0)
    derivative = 0.5 / length**2
    assert length_information(1.0, length, 0.5, 0.5) == pytest.approx(
        float(Q(5, 9)) * derivative**2
    )


def test_insufficient_and_weak_designs_and_invalid_domain() -> None:
    assert length_information(0.0, 1.0, 0.5, 0.5) == 0.0
    assert length_information(100.0, 1.0, 0.5, 0.5) < 1e-75
    assert length_information(1.0, 1.0, 0.5, 0.5) > 0
    with pytest.raises(ValueError):
        correlation_information(Q(1, 2), Q(0), Q(0))
    with pytest.raises(ValueError):
        length_information(1.0, 0.0, 0.0, 1.0)
    with pytest.raises(ValueError, match="not representable"):
        length_information(1.0, 1e-300, 0.0, 0.5)
    with pytest.raises(ValueError, match="not representable"):
        length_information(1.0, 1.0, 1e300, 1e-300)
