"""REVEALS keeps detectable PPE uncertainty until numeric admission."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.regional import REVEALS

_masked_array = cast(Any, np.ma).array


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


@pytest.mark.parametrize("kind", ["list", "masked", "mixed"])
def test_reveals_refuses_invalid_error_before_calling_draw_callbacks(kind: str) -> None:
    calls: list[str] = []

    def ppefun(*args: Any, **kwargs: Any) -> Any:
        calls.append("ppe")
        return [1, 1]

    def pollenfun(*args: Any, **kwargs: Any) -> Any:
        calls.append("pollen")
        return [1, 1]

    if kind == "masked":
        ppes: Any = _masked_array([[1, Decimal("1e-400")], [1, 0]], dtype=object)
    elif kind == "mixed":
        ppes = [_masked_array([1, 0]), pd.Series([1, Decimal("1e-400")])]
    else:
        ppes = _ppes(Decimal("1e-400"), "list")
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS(
            [0, 1, 1],
            n=1,
            ppes=ppes,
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


@pytest.mark.parametrize("kind", ["masked", "series_first", "series_last"])
@pytest.mark.parametrize("stochastic", [False, True])
@pytest.mark.parametrize("error", [Decimal("-1e-400"), Decimal("1e-400")])
def test_reveals_refuses_lost_error_in_mixed_and_unmasked_inputs(
    kind: str, stochastic: bool, error: Decimal
) -> None:
    series = pd.Series([1, error], index=["mean", "error"])
    clean = _masked_array([1, 0], dtype=object)
    if kind == "masked":
        ppes: Any = _masked_array([[1, error], [1, 0]], dtype=object)
    else:
        ppes = [series, clean] if kind == "series_first" else [clean, series]
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS([0, 1, 1], n=1, ppes=ppes, deposition=[1, 1], stochastic=stochastic)
    assert series.iloc[1] == error


@pytest.mark.parametrize("mixed", [False, True])
def test_reveals_still_refuses_a_masked_ppe_error(mixed: bool) -> None:
    if mixed:
        ppes: Any = [pd.Series([1, 0]), _masked_array([1, 0], mask=[False, True])]
    else:
        ppes = _masked_array([[1, 0], [1, 0]], mask=[[False, True], [False, False]])
    with pytest.raises(ValidationError, match="masked"):
        REVEALS([0, 1, 1], n=1, ppes=ppes, deposition=[1, 1], stochastic=False)


def test_reveals_does_not_reconvert_opaque_error_in_mixed_rows() -> None:
    class OpaqueZero:
        def __init__(self) -> None:
            self.calls = 0

        def __float__(self) -> float:
            self.calls += 1
            return 0.0

    value = OpaqueZero()
    ppes = [pd.Series([1, value]), _masked_array([1, 0], dtype=object)]
    REVEALS([0, 1, 1], n=1, ppes=ppes, deposition=[1, 1], stochastic=False)
    assert value.calls == 1


@pytest.mark.parametrize("opaque_first", [False, True])
def test_known_error_is_checked_even_with_an_opaque_row(opaque_first: bool) -> None:
    class OpaqueRow(list[object]):
        pass

    ordinary = [1, Decimal("-1e-400")]
    opaque = OpaqueRow([1, 0])
    ppes = [opaque, ordinary] if opaque_first else [ordinary, opaque]
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS([0, 1, 1], n=1, ppes=ppes, deposition=[1, 1], stochastic=False)


def test_reveals_does_not_inspect_an_opaque_row_twice() -> None:
    class OpaqueRow(list[int]):
        def __init__(self) -> None:
            super().__init__([1, 0])
            self.index_reads = 0

        def __getitem__(self, index: Any) -> Any:
            self.index_reads += 1
            return super().__getitem__(index)

    row = OpaqueRow()
    REVEALS([0, 1, 1], n=1, ppes=[row, [1, 0]], deposition=[1, 1], stochastic=False)
    assert row.index_reads == 0


@pytest.mark.parametrize("kind", ["list", "tuple", "array", "dataframe"])
@pytest.mark.parametrize("error", [Decimal("1e-400"), Decimal("-1e-400")])
def test_reveals_refuses_underflow_inside_zero_dimensional_array(
    kind: str, error: Decimal
) -> None:
    """A nested scalar container must not erase detectable source uncertainty."""
    ppes = _ppes(np.array(error, dtype=object), kind)
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS([0, 1, 1], n=1, ppes=ppes, deposition=[1, 1], stochastic=False)


def test_reveals_snapshots_uncertainty_before_opaque_mean_conversion() -> None:
    """A mean converter cannot mutate known error support before inspection."""
    row: list[Any] = [None, Decimal("1e-400")]

    class MutatingMean:
        def __float__(self) -> float:
            row[1] = Decimal(0)
            return 1.0

    row[0] = MutatingMean()
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS([0, 1, 1], n=1, ppes=[row, [1, 0]], deposition=[1, 1], stochastic=False)


@pytest.mark.parametrize("error", [Decimal(0), Decimal("0.001")])
def test_reveals_retains_zero_and_representable_nested_error(error: Decimal) -> None:
    """Known zeros and ordinary finite errors remain accepted."""
    nested = np.array(error, dtype=object)
    result = REVEALS(
        [0, 1, 1],
        n=1,
        ppes=_ppes(nested, "list"),
        deposition=[1, 1],
        stochastic=False,
        return_samples=True,
    )
    assert result["samples"].shape == (1, 2)
    assert nested.item() == error


def test_reveals_refuses_cyclic_nested_error() -> None:
    """A self-referential source cannot hang uncertainty inspection."""
    cyclic = np.empty((), dtype=object)
    cyclic[()] = cyclic
    with pytest.raises(ValidationError, match="cycle"):
        REVEALS([0, 1, 1], n=1, ppes=_ppes(cyclic, "list"), deposition=[1, 1])


def test_reveals_refuses_oversized_nested_error_snapshot() -> None:
    """The snapshot must refuse before copying an oversized nested array."""
    oversized = np.ones(100_000)
    with pytest.raises(ValidationError, match="snapshot traversal budget"):
        REVEALS([0, 1, 1], n=1, ppes=_ppes(oversized, "list"), deposition=[1, 1])


def test_reveals_refuses_masked_nested_error() -> None:
    """A nested masked scalar is missing, not its backing zero."""
    masked = _masked_array(0, mask=True)
    with pytest.raises(ValidationError, match="masked"):
        REVEALS([0, 1, 1], n=1, ppes=_ppes(masked, "list"), deposition=[1, 1])


def test_reveals_accepts_valid_extra_parameter_columns() -> None:
    """Snapshot budgeting follows the supplied width of valid PPE rows."""
    ppes = [[1.0, 0.1, *([0.0] * 600)], [2.0, 0.1, *([0.0] * 600)]]
    result = REVEALS([0, 1, 1], n=1, ppes=ppes, deposition=[1, 1], stochastic=False)
    assert result["meansim"].shape == (2,)


@pytest.mark.parametrize("invalid", ["bad", b"bad"])
def test_reveals_invalid_nested_error_keeps_public_validation_error(
    invalid: str | bytes,
) -> None:
    """Invalid source text must not leak conversion exceptions."""
    with pytest.raises(ValidationError, match="ppe.error"):
        REVEALS([0, 1, 1], n=1, ppes=_ppes(invalid, "list"), deposition=[1, 1])
