"""REVEALS keeps detectable PPE uncertainty until numeric admission."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.regional import REVEALS


def _ppes(error: object, kind: str) -> Any:
    if kind == "dataframe":
        return pd.DataFrame({"ppe": [1, 1], "ppe.error": [error, 0]})
    if kind == "array":
        return np.array([[1, error], [1, 0]], dtype=object)
    if kind == "tuple":
        return ((1, error), (1, 0))
    return [[1, error], [1, 0]]


@pytest.mark.parametrize("kind", ["list", "tuple", "array", "dataframe"])
@pytest.mark.parametrize("stochastic", [False, True])
@pytest.mark.parametrize(
    "error",
    [Decimal("-1e-400"), Decimal("1e-400"), Fraction(-1, 10**400), "1e-400"],
)
def test_reveals_refuses_detectable_ppe_error_underflow(
    error: object, kind: str, stochastic: bool
) -> None:
    ppes = _ppes(error, kind)
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS([0, 1, 1], n=1, ppes=ppes, deposition=[1, 1], stochastic=stochastic)
    actual = ppes["ppe.error"].iloc[0] if isinstance(ppes, pd.DataFrame) else ppes[0][1]
    assert actual == error


@pytest.mark.parametrize("kind", ["list", "tuple", "array", "dataframe"])
@pytest.mark.parametrize("stochastic", [False, True])
@pytest.mark.parametrize("error", [Decimal("0"), Decimal("5e-324")])
def test_reveals_preserves_zero_and_representable_subnormal_ppe_error(
    error: Decimal, kind: str, stochastic: bool
) -> None:
    result = REVEALS(
        [0, 1, 1],
        n=1,
        ppes=_ppes(error, kind),
        deposition=[1, 1],
        stochastic=stochastic,
        rng=1,
        return_samples=True,
    )
    assert result["samples"].shape == (1, 2)


@pytest.mark.parametrize("kind", ["list", "tuple", "array", "dataframe"])
def test_reveals_still_refuses_representable_negative_ppe_error(kind: str) -> None:
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS(
            [0, 1, 1],
            n=1,
            ppes=_ppes(Decimal("-1e-6"), kind),
            deposition=[1, 1],
            stochastic=False,
        )


def test_reveals_refuses_extended_precision_ppe_error_lost_to_zero() -> None:
    value = np.longdouble("1e-400")
    if value == 0:
        pytest.skip("platform longdouble cannot represent the source value")
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS(
            [0, 1, 1],
            n=1,
            ppes=_ppes(value, "array"),
            deposition=[1, 1],
            stochastic=False,
        )


def test_reveals_refuses_invalid_error_before_calling_draw_callbacks() -> None:
    calls: list[str] = []

    def ppefun(*args: Any, **kwargs: Any) -> Any:
        calls.append("ppe")
        return [1, 1]

    def pollenfun(*args: Any, **kwargs: Any) -> Any:
        calls.append("pollen")
        return [1, 1]

    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS(
            [0, 1, 1],
            n=1,
            ppes=_ppes(Decimal("1e-400"), "list"),
            deposition=[1, 1],
            ppefun=ppefun,
            pollenfun=pollenfun,
        )
    assert calls == []


@pytest.mark.parametrize("kind,expected_calls", [("list", 1), ("dataframe", 2)])
def test_reveals_does_not_repeat_opaque_ppe_error_conversion(
    kind: str, expected_calls: int
) -> None:
    class OpaqueZero:
        def __init__(self) -> None:
            self.calls = 0

        def __float__(self) -> float:
            self.calls += 1
            return 0.0

    value = OpaqueZero()
    REVEALS(
        [0, 1, 1], n=1, ppes=_ppes(value, kind), deposition=[1, 1], stochastic=False
    )
    assert value.calls == expected_calls
