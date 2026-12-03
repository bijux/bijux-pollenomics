"""Integer-valued LRA controls must not be rounded before admission."""

from decimal import Decimal
from enum import IntEnum
from fractions import Fraction

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig, RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import integer


@pytest.mark.parametrize(
    "value",
    [
        2**53 + 1,
        np.int64(2**53 + 1),
        "9007199254740993",
        Decimal("9007199254740993"),
        Fraction(9007199254740993, 1),
        [9007199254740993],
    ],
)
def test_large_integers_keep_their_exact_value(value: object) -> None:
    assert integer(value, "n", minimum=0) == 2**53 + 1


@pytest.mark.parametrize(
    "value",
    [
        "1.0000000000000001",
        Decimal("2.0000000000000001"),
        Fraction(20000000000000001, 10000000000000000),
        -0.1,
        True,
        np.bool_(True),
        float("nan"),
        float("inf"),
        complex(2, 0),
        np.ma.array([2], mask=[True]),
    ],
)
def test_fractional_boolean_nonfinite_complex_and_masked_values_refuse(
    value: object,
) -> None:
    with pytest.raises(ValidationError):
        integer(value, "n", minimum=0)


@pytest.mark.parametrize(
    "value",
    [
        2,
        2.0,
        "2",
        "2.0",
        "2e0",
        b"2.0",
        np.bytes_("2"),
        np.str_("2"),
        Decimal("2.00"),
        Fraction(4, 2),
        np.array([2]),
        np.longdouble("2"),
    ],
)
def test_existing_exact_integral_forms_remain_valid(value: object) -> None:
    assert integer(value, "n") == 2


@pytest.mark.parametrize("value", ["1e1000000000", Decimal("1e1000000000"), 2**1024])
def test_excessive_integer_magnitude_refuses_before_allocation(value: object) -> None:
    with pytest.raises(ValidationError):
        integer(value, "n", minimum=0)


def test_configuration_rejects_fractional_count_controls_before_execution() -> None:
    with pytest.raises(ValidationError, match="iterations"):
        RevealsConfig("lake", 300, iterations=Decimal("2.0000000000000001"))
    with pytest.raises(ValidationError, match="repeats"):
        LoveConfig("analytical", "lake", 300, 12.9, 10, repeats="2.0000000000000001")


def test_configuration_preserves_large_exact_iteration_control() -> None:
    config = RevealsConfig("lake", 300, iterations=2**53 + 1, stochastic=False)
    assert config.iterations == config.as_dict()["iterations"] == 2**53 + 1


def test_integer_magnitude_boundary_and_preexisting_float_representation() -> None:
    assert integer(2**1024 - 1, "n", minimum=0) == 2**1024 - 1
    assert integer(Decimal("0e1000000000"), "n", minimum=0) == 0
    represented = float(2**53 + 1)
    assert integer(represented, "n", minimum=0) == int(represented)
    with pytest.raises(ValidationError):
        integer(np.nextafter(2.0, 3.0), "n", minimum=0)


def test_float_only_custom_object_is_not_accepted_as_exact_integer() -> None:
    class FloatOnly:
        def __float__(self) -> float:
            return 2.0

    with pytest.raises(ValidationError):
        integer(FloatOnly(), "n", minimum=0)


def test_integer_subtype_uses_its_stored_value_not_custom_coercion() -> None:
    class Count(IntEnum):
        TWO = 2

    class CustomInt(int):
        def __int__(self) -> int:
            return 99

    assert integer(Count.TWO, "n") == 2
    assert integer(CustomInt(2), "n") == 2


def test_numpy_extended_float_keeps_its_represented_integer() -> None:
    value = np.longdouble("9007199254740993")
    assert integer(value, "n") == int(value)
