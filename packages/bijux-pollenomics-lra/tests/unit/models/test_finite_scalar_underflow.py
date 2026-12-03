"""Known scalar forms retain nonzero support before binary64 conversion."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.dispersal.two_anchor_receiver import (
    two_anchor_inverse_square_angular_mean,
)
from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import finite_number


@pytest.mark.parametrize(
    "value",
    [
        "-1e-9999",
        "+1e-9999",
        "  -١e-٩٩٩٩  ",
        "1_0e-9999",
        b"1e-9999",
        np.str_("1e-9999"),
        np.array(["-1e-9999"]),
        Decimal("-1e-9999"),
        Fraction(1, 10**1000),
    ],
)
def test_nonzero_known_scalar_rounding_to_zero_refuses(value: object) -> None:
    with pytest.raises(ValidationError, match="zero"):
        finite_number(value, "radius", minimum=0)


@pytest.mark.parametrize(
    "value",
    [
        "-0e-9999",
        "0e999999999999999999999",
        "  ٠e-٩٩٩٩  ",
        b"+0e-9999",
        np.bytes_(b"-0e-9999"),
        np.array(["0e999999999999999999999"]),
        Decimal("-0"),
        Fraction(0, 1),
        -0.0,
    ],
)
def test_true_zero_scalar_is_preserved(value: object) -> None:
    assert finite_number(value, "radius", minimum=0) == 0.0


@pytest.mark.parametrize("value", ["5e-324", "١e-٣٢٣", b"1e-323", Decimal("5e-324")])
def test_representable_positive_subnormal_is_admitted(value: object) -> None:
    assert finite_number(value, "value") > 0


def test_negative_tiny_radius_cannot_become_zero_geometry() -> None:
    negative: Any = "-1e-9999"
    zero: Any = "-0e-9999"
    with pytest.raises(ValidationError, match="zero"):
        two_anchor_inverse_square_angular_mean(negative, (1.0, 0.0), (2.0, 0.0))
    assert two_anchor_inverse_square_angular_mean(zero, (1.0, 0.0), (2.0, 0.0)) == 0.8


def test_negative_tiny_optimizer_tolerance_cannot_become_zero_configuration() -> None:
    negative: Any = "-1e-9999"
    zero: Any = "-0e-9999"
    with pytest.raises(ValidationError, match="zero"):
        LoveConfig("analytical", "lake", 300, 12.9, 10, optimizer_tolerance=negative)
    assert (
        LoveConfig(
            "analytical", "lake", 300, 12.9, 10, optimizer_tolerance=zero
        ).optimizer_tolerance
        == 0
    )


def test_custom_float_protocol_with_no_trusted_source_value_remains_unchanged() -> None:
    class Custom:
        def __float__(self) -> float:
            return 0.0

    assert finite_number(Custom(), "value") == 0.0


@pytest.mark.skipif(
    bool(np.finfo(np.longdouble).tiny >= np.finfo(float).tiny),
    reason="Host longdouble has no extended exponent range",
)
def test_extended_nonzero_float_lost_to_binary64_refuses() -> None:
    value: Any = np.longdouble("1e-400")
    assert value > 0 and float(value) == 0
    with pytest.raises(ValidationError, match="zero"):
        finite_number(value, "value")
