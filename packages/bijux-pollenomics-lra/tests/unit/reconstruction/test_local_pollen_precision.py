"""Local pollen inputs must retain detectable nonzero support."""

from array import array
from decimal import Decimal
from fractions import Fraction
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import sample_counts
from bijux_pollenomics_lra.reconstruction.preparation import prepare_analytical_inputs


@pytest.mark.parametrize(
    "value",
    [
        "1e-400",
        "-1e-400",
        b"1e-400",
        np.str_("1e-400"),
        Decimal("1e-400"),
        Decimal("-1e-400"),
        Fraction(1, 10**400),
        Fraction(-1, 10**400),
    ],
)
@pytest.mark.parametrize("frame", [False, True])
def test_local_sample_refuses_nonzero_pollen_lost_to_zero(
    value: object, frame: bool
) -> None:
    sample = (
        pd.DataFrame({"age": [100], "a": [value], "b": [1]})
        if frame
        else [100, value, 1]
    )
    with pytest.raises(ValidationError, match="rounded to zero"):
        sample_counts(sample, "local_pollen")


def test_analytical_preparation_refuses_lost_local_support() -> None:
    sample = pd.DataFrame({"age": [100], "a": [Decimal("-1e-400")], "b": [1]})
    ppe = pd.DataFrame({"ppe": [1, 1], "ppe.error": [0, 0]})
    with pytest.raises(ValidationError, match="rounded to zero"):
        prepare_analytical_inputs(
            sample, None, ppe, {}, stochastic=False, needs_regional_deposition=False
        )


def test_analytical_preparation_refuses_inexact_integer_count() -> None:
    sample = pd.DataFrame({"age": [100.5], "a": [2**53 + 1], "b": [1]})
    ppe = pd.DataFrame({"ppe": [1, 1], "ppe.error": [0, 0]})
    with pytest.raises(ValidationError, match="integer.*representable"):
        prepare_analytical_inputs(
            sample, None, ppe, {}, stochastic=False, needs_regional_deposition=False
        )


@pytest.mark.parametrize("frame", [False, True])
def test_local_sample_refuses_nonfinite_total_from_finite_counts(frame: bool) -> None:
    sample = (
        pd.DataFrame({"age": [100], "a": [1e308], "b": [1e308]})
        if frame
        else [100, 1e308, 1e308]
    )
    with pytest.raises(ValidationError, match="total.*finite"):
        sample_counts(sample, "local_pollen")


def test_local_sample_accepts_large_finite_total() -> None:
    counts, _, _ = sample_counts([100, 8e307, 8e307])
    assert counts.tolist() == [8e307, 8e307]


def test_true_zero_and_tiny_coordinate_remain_admissible() -> None:
    counts, _, age = sample_counts([0, Decimal("0"), 1])
    assert counts.tolist() == [0, 1]
    assert age == 0
    counts, _, _ = sample_counts([0, 5e-324, 1])
    assert counts[0] == 5e-324
    counts, _, age = sample_counts(["1e-400", 0, 1])
    assert counts.tolist() == [0, 1]
    assert age == 0


@pytest.mark.parametrize("value", [2**53 + 1, np.uint64(2**53 + 1)])
@pytest.mark.parametrize("kind", ["frame", "series", "list", "array"])
def test_sample_refuses_integer_count_lost_in_float_conversion(
    kind: str, value: object
) -> None:
    sample: Any
    if kind == "frame":
        sample = pd.DataFrame({"age": [0.5], "a": [value], "b": [1]})
    elif kind == "series":
        sample = pd.Series([0.5, value, 1], dtype=object)
    elif kind == "array":
        sample = np.array([0.5, value, 1], dtype=object)
    else:
        sample = [0.5, value, 1]
    with pytest.raises(ValidationError, match="integer.*representable"):
        sample_counts(sample)


def test_sample_accepts_exact_large_integer_and_fractional_weight() -> None:
    sample = pd.DataFrame({"age": [0.5], "a": [np.uint64(2**53 + 2)], "b": [1.5]})
    counts, taxa, coordinate = sample_counts(sample)
    assert counts.tolist() == [2**53 + 2, 1.5]
    assert taxa == ["a", "b"]
    assert coordinate == 0.5


@pytest.mark.parametrize(
    "value",
    [
        "9007199254740993",
        b"9007199254740993",
        "9.007199254740993e15",
        Decimal("9007199254740993"),
        Fraction(9007199254740993),
    ],
)
def test_sample_refuses_inexact_integer_representations(value: object) -> None:
    with pytest.raises(ValidationError, match="integer.*representable"):
        sample_counts([0, value, 1])


def test_sample_rejects_scalar_with_validation_error() -> None:
    with pytest.raises(ValidationError):
        sample_counts(1)  # type: ignore[arg-type]


def test_sample_refuses_inexact_counts_in_supported_sequence_types() -> None:
    class SampleList(list[int]):
        pass

    class SampleInteger(int):
        pass

    samples = [
        range(2**53, 2**53 + 3),
        array("Q", [1, 2**53 + 1]),
        SampleList([1, 2**53 + 1]),
        [1, SampleInteger(2**53 + 1)],
    ]
    for sample in samples:
        with pytest.raises(ValidationError, match="integer.*representable"):
            sample_counts(sample)


def test_sample_accepts_representable_supported_sequences() -> None:
    class SampleList(list[int]):
        pass

    for sample in (range(2, 5), array("Q", [1, 2**53 + 2]), SampleList([1, 2])):
        counts, _, _ = sample_counts(sample)
        assert counts.tolist() == list(sample)[1:]


def test_sample_refuses_integer_subclass_changing_float_conversion() -> None:
    class MisleadingInteger(int):
        def __float__(self) -> float:
            return 7.0

    sample = np.array([0, MisleadingInteger(2), 1], dtype=object)
    with pytest.raises(ValidationError, match="integer.*representable"):
        sample_counts(sample)


def test_sample_snapshots_object_array_before_numeric_conversion() -> None:
    class MutatingNumber:
        def __float__(self) -> float:
            source[2] = 2**53 + 1
            return 1.0

    source = np.array([0, MutatingNumber(), 1], dtype=object)
    counts, _, _ = sample_counts(source)
    assert counts.tolist() == [1.0, 1.0]


def test_sample_snapshots_nested_scalar_before_numeric_conversion() -> None:
    scalar = np.array(1, dtype=object)

    class MutatingNumber:
        def __float__(self) -> float:
            scalar[()] = 2**53 + 1
            return 1.0

    source = np.empty(3, dtype=object)
    source[:] = [0, MutatingNumber(), scalar]
    counts, _, _ = sample_counts(source)
    assert counts.tolist() == [1.0, 1.0]


def test_sample_refuses_recursive_scalar_container() -> None:
    scalar = np.empty((), dtype=object)
    scalar[()] = scalar
    source = np.empty(2, dtype=object)
    source[:] = [0, scalar]
    with pytest.raises(ValidationError, match="recursive scalar"):
        sample_counts(source)


def test_dataframe_snapshots_count_before_coordinate_conversion() -> None:
    scalar = np.array(1, dtype=object)

    class MutatingCoordinate:
        def __float__(self) -> float:
            scalar[()] = 2**53 + 1
            return 1.0

    sample = pd.DataFrame({"age": [MutatingCoordinate()], "a": [scalar]})
    counts, _, coordinate = sample_counts(sample)
    assert counts.tolist() == [1.0]
    assert coordinate == 1.0


def test_dataframe_snapshots_count_before_taxon_label_conversion() -> None:
    scalar = np.array(1, dtype=object)

    class MutatingLabel:
        def __str__(self) -> str:
            scalar[()] = 2**53
            return "oak"

    sample = pd.DataFrame([[0, scalar]], columns=["age", MutatingLabel()])
    counts, taxa, _ = sample_counts(sample)
    assert counts.tolist() == [1.0]
    assert taxa == ["oak"]


@pytest.mark.parametrize("kind", ["frame", "series", "list", "array"])
def test_sample_rejects_boolean_count_in_mixed_containers(kind: str) -> None:
    sample: Any
    if kind == "frame":
        sample = pd.DataFrame({"age": [0.5], "a": [True], "b": [1]})
    elif kind == "series":
        sample = pd.Series([0.5, True, 1], dtype=object)
    elif kind == "array":
        sample = np.array([0.5, True, 1], dtype=object)
    else:
        sample = [0.5, True, 1]
    with pytest.raises(ValidationError, match="excluding booleans"):
        sample_counts(sample)


def test_series_and_extended_precision_pollen_are_checked() -> None:
    with pytest.raises(ValidationError, match="rounded to zero"):
        sample_counts(pd.Series([100, "1e-400", 1], dtype=object))
    with np.errstate(over="ignore", under="ignore"):
        tiny = np.longdouble("1e-400")
    if tiny == 0:
        pytest.skip("platform long double cannot represent this input")
    with pytest.raises(ValidationError, match="rounded to zero"):
        sample_counts([100, tiny, 1])


def test_unmasked_pollen_array_refuses_lost_support() -> None:
    source: np.ndarray = np.ma.array(
        [0, Decimal("1e-400"), 1], dtype=object, mask=False
    )
    with pytest.raises(ValidationError, match="rounded to zero"):
        sample_counts(source)


class OpaqueNumber:
    def __init__(self) -> None:
        self.calls = 0

    def __float__(self) -> float:
        self.calls += 1
        return 1.0


@pytest.mark.parametrize("opaque_first", [True, False])
def test_opaque_values_do_not_hide_underflow_or_convert_twice(
    opaque_first: bool,
) -> None:
    opaque = OpaqueNumber()
    values = [opaque, "1e-400"] if opaque_first else ["1e-400", opaque]
    with pytest.raises(ValidationError, match="rounded to zero"):
        sample_counts([0, *values])
    assert opaque.calls == 1


def test_opaque_value_with_true_zero_converts_once() -> None:
    opaque = OpaqueNumber()
    counts, _, _ = sample_counts([0, opaque, 0])
    assert counts.tolist() == [1, 0]
    assert opaque.calls == 1


def test_lov_refuses_lost_supplied_count_support() -> None:
    from bijux_pollenomics_lra.reconstruction.analytical import lov

    sample = pd.DataFrame({"age": [1], "A": [1], "B": [1]})
    params = {
        "ppes": pd.DataFrame(
            {
                "Taxon": ["A", "B"],
                "fallspeed": [0.02, 0.03],
                "ppe": [1, 1],
                "ppe.error": [0, 0],
            }
        ),
        "error": False,
    }
    opaque = OpaqueNumber()
    with pytest.raises(ValidationError, match="rounded to zero"):
        lov(sample, [0, 0], params, counts=[opaque, "1e-400"], stochastic=False)
    assert opaque.calls == 1


@pytest.mark.parametrize("unmasked", [False, True])
def test_analytical_rings_refuse_lost_supplied_count_support(
    monkeypatch: pytest.MonkeyPatch, unmasked: bool
) -> None:
    from bijux_pollenomics_lra.reconstruction import analytical

    sample = pd.DataFrame({"age": [1], "A": [1], "B": [1]})
    ppe = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "fallspeed": [0.02, 0.03],
            "ppe": [1, 1],
            "ppe.error": [0, 0],
        }
    )
    params = {
        "ppes": ppe,
        "fallspeed": ppe[["Taxon", "fallspeed"]],
        "dBasinLocal": 10,
        "dwm": "lsm unstable",
        "error": False,
    }
    radii = pd.DataFrame({"inner": [6], "outer": [10], "mean": [8]})
    monkeypatch.setattr(analytical, "DispersalFactorK", lambda *_args: 1.0)
    opaque = OpaqueNumber()
    draws: object = [[["-1e-400", opaque]]]
    if unmasked:
        draws = np.ma.array(draws, dtype=object, mask=False)
    with pytest.raises(ValidationError, match="rounded to zero"):
        analytical.LOVEr(
            sample,
            sample,
            params,
            radii,
            1,
            repeats=1,
            stochastic=False,
            regional_cover_draws=[[0.5, 0.5]],
            local_count_draws=draws,
        )
    assert opaque.calls == 1
