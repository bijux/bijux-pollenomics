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
def test_local_sample_retains_finite_counts_when_total_overflows(frame: bool) -> None:
    sample = (
        pd.DataFrame({"age": [100], "a": [1e308], "b": [1e308]})
        if frame
        else [100, 1e308, 1e308]
    )
    counts, _, _ = sample_counts(sample, "local_pollen")
    assert counts.tolist() == [1e308, 1e308]


def test_local_sample_accepts_large_finite_total() -> None:
    counts, _, _ = sample_counts([100, 8e307, 8e307])
    assert counts.tolist() == [8e307, 8e307]


def test_true_zero_and_representable_tiny_values_remain_admissible() -> None:
    counts, _, age = sample_counts([0, Decimal("0"), 1])
    assert counts.tolist() == [0, 1]
    assert age == 0
    counts, _, _ = sample_counts([0, 5e-324, 1])
    assert counts[0] == 5e-324
    for sample in ([0, -0.0, 1], pd.DataFrame({"age": [0], "a": [-0.0], "b": [1]})):
        counts, _, _ = sample_counts(sample)
        assert counts[0] == 0 and np.signbit(counts[0])


@pytest.mark.parametrize(
    "coordinate", ["1e-400", Decimal("-1e-400"), Fraction(1, 10**400)]
)
@pytest.mark.parametrize("frame", [False, True])
def test_local_sample_refuses_coordinate_lost_to_zero(
    coordinate: object, frame: bool
) -> None:
    sample = (
        pd.DataFrame({"age": [coordinate], "a": [0], "b": [1]})
        if frame
        else [coordinate, 0, 1]
    )
    with pytest.raises(ValidationError, match="coordinate.*rounded to zero"):
        sample_counts(sample)


@pytest.mark.parametrize(
    "sample",
    [
        "123",
        b"123",
        bytearray(b"123"),
        memoryview(b"123"),
        {1: 10, 2: 20, 3: 30},
        {1, 2, 3},
    ],
)
def test_sample_refuses_text_and_mapping_containers(sample: object) -> None:
    with pytest.raises(ValidationError, match="ordered sample"):
        sample_counts(sample)  # type: ignore[arg-type]


@pytest.mark.parametrize("frame", [False, True])
@pytest.mark.parametrize("value", [np.array(True), np.array(False)])
def test_sample_refuses_boolean_scalar_arrays(value: object, frame: bool) -> None:
    sample = (
        pd.DataFrame({"age": [0], "a": pd.Series([value], dtype=object), "b": [1]})
        if frame
        else [0, value, 1]
    )
    with pytest.raises(ValidationError, match="booleans"):
        sample_counts(sample)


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


@pytest.mark.parametrize("kind", ["frame", "series", "list", "array"])
@pytest.mark.parametrize("coordinate", [2**53 + 1, "9007199254740993"])
def test_sample_refuses_inexact_integer_coordinate(
    kind: str, coordinate: object
) -> None:
    values = [coordinate, 2, 1]
    sample: Any
    if kind == "frame":
        sample = pd.DataFrame({"age": [coordinate], "oak": [2], "pine": [1]})
    elif kind == "series":
        sample = pd.Series(values, dtype=object)
    elif kind == "array":
        sample = np.array(values, dtype=object)
    else:
        sample = values
    with pytest.raises(ValidationError, match="integer.*representable"):
        sample_counts(sample)


def test_sample_accepts_exact_large_integer_coordinate() -> None:
    assert sample_counts([2**53 + 2, 2, 1])[2] == float(2**53 + 2)


def test_sample_accepts_exact_large_integer_and_fractional_weight() -> None:
    sample = pd.DataFrame({"age": [0.5], "a": [np.uint64(2**53 + 2)], "b": [1.5]})
    counts, taxa, coordinate = sample_counts(sample)
    assert counts.tolist() == [2**53 + 2, 1.5]
    assert taxa == ["a", "b"]
    assert coordinate == 0.5


def test_labelled_frame_and_series_have_declared_taxon_semantics() -> None:
    frame = pd.DataFrame({"age": [0], "oak": [2], "pine": [3]})
    series = pd.Series([0, 2, 3], index=["age", "oak", "pine"])
    assert sample_counts(frame)[1] == ["oak", "pine"]
    assert sample_counts(series)[1] == ["taxon_1", "taxon_2"]


@pytest.mark.parametrize("frame", [False, True])
@pytest.mark.parametrize("position", ["coordinate", "count"])
def test_opaque_negative_zero_cannot_hide_source_sign(
    frame: bool, position: str
) -> None:
    class OpaqueNegative:
        def __float__(self) -> float:
            return -0.0

    coordinate: object = OpaqueNegative() if position == "coordinate" else 0
    count: object = OpaqueNegative() if position == "count" else 2
    sample = (
        pd.DataFrame({"age": [coordinate], "oak": [count], "pine": [1]})
        if frame
        else [coordinate, count, 1]
    )
    with pytest.raises(ValidationError, match="unsupported numeric scalar"):
        sample_counts(sample)


@pytest.mark.parametrize("frame", [False, True])
def test_boolean_scalar_array_is_not_a_coordinate(frame: bool) -> None:
    coordinate = np.array(True)
    sample = (
        pd.DataFrame({"age": [coordinate], "oak": [2], "pine": [1]})
        if frame
        else [coordinate, 2, 1]
    )
    with pytest.raises(ValidationError, match="booleans"):
        sample_counts(sample)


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


def test_sample_refuses_mutating_opaque_array_value_before_conversion() -> None:
    class MutatingNumber:
        def __float__(self) -> float:
            source[2] = 2**53 + 1
            return 1.0

    source = np.array([0, MutatingNumber(), 1], dtype=object)
    with pytest.raises(ValidationError, match="unsupported numeric scalar"):
        sample_counts(source)
    assert source[2] == 1


def test_sample_refuses_opaque_value_before_mutating_nested_scalar() -> None:
    scalar = np.array(1, dtype=object)

    class MutatingNumber:
        def __float__(self) -> float:
            scalar[()] = 2**53 + 1
            return 1.0

    source = np.empty(3, dtype=object)
    source[:] = [0, MutatingNumber(), scalar]
    with pytest.raises(ValidationError, match="unsupported numeric scalar"):
        sample_counts(source)
    assert scalar.item() == 1


def test_sample_refuses_recursive_scalar_container() -> None:
    scalar = np.empty((), dtype=object)
    scalar[()] = scalar
    source = np.empty(2, dtype=object)
    source[:] = [0, scalar]
    with pytest.raises(ValidationError, match="recursive scalar"):
        sample_counts(source)


def test_dataframe_refuses_opaque_coordinate_without_mutating_count() -> None:
    scalar = np.array(1, dtype=object)

    class MutatingCoordinate:
        def __float__(self) -> float:
            scalar[()] = 2**53 + 1
            return 1.0

    sample = pd.DataFrame({"age": [MutatingCoordinate()], "a": [scalar]})
    with pytest.raises(ValidationError, match="unsupported numeric scalar"):
        sample_counts(sample)
    assert scalar.item() == 1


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
def test_opaque_values_are_refused_without_conversion(
    opaque_first: bool,
) -> None:
    opaque = OpaqueNumber()
    values = [opaque, "1e-400"] if opaque_first else ["1e-400", opaque]
    with pytest.raises(ValidationError, match="unsupported numeric scalar"):
        sample_counts([0, *values])
    assert opaque.calls == 0


def test_opaque_value_with_true_zero_is_refused_without_conversion() -> None:
    opaque = OpaqueNumber()
    with pytest.raises(ValidationError, match="unsupported numeric scalar"):
        sample_counts([0, opaque, 0])
    assert opaque.calls == 0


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


@pytest.mark.parametrize("kind", ["list", "series", "array", "frame"])
@pytest.mark.parametrize("value", [2**53 + 1, True])
def test_local_masked_scalar_cannot_hide_integer_or_boolean(
    kind: str, value: int | bool
) -> None:
    scalar: Any = np.ma.array(value, mask=False)
    if kind == "frame":
        sample: Any = pd.DataFrame(
            {"age": [0.5], "a": pd.Series([scalar], dtype=object), "b": [1]}
        )
    elif kind == "series":
        sample = pd.Series([0.5, scalar, 1], dtype=object)
    elif kind == "array":
        sample = np.array([0.5, scalar, 1], dtype=object)
    else:
        sample = [0.5, scalar, 1]
    with pytest.raises(ValidationError):
        sample_counts(sample, "local_pollen")


def test_public_love_refuses_masked_inexact_native_count() -> None:
    from bijux_pollenomics_lra.models.configuration import LoveConfig
    from bijux_pollenomics_lra.resources.examples import load_love_example
    from bijux_pollenomics_lra.workflows.local import run_love

    local, regional, params, rings = load_love_example()
    name = local.columns[1]
    local[name] = local[name].astype(object)
    local_any: Any = local
    local_any.iat[0, 1] = np.ma.array(2**53 + 1, mask=False)
    with pytest.raises(ValidationError, match="integer.*representable"):
        run_love(
            local,
            regional,
            params["ppes"],
            rings,
            LoveConfig(
                "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
            ),
        )


def test_public_love_refuses_opaque_sample_without_conversion() -> None:
    from bijux_pollenomics_lra.models.configuration import LoveConfig
    from bijux_pollenomics_lra.resources.examples import load_love_example
    from bijux_pollenomics_lra.workflows.local import run_love

    local, regional, params, rings = load_love_example()
    name = local.columns[1]
    local[name] = local[name].astype(object)
    opaque = OpaqueNumber()
    local.iat[0, 1] = opaque
    with pytest.raises(ValidationError, match="unsupported numeric scalar"):
        run_love(
            local,
            regional,
            params["ppes"],
            rings,
            LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2),
        )
    assert opaque.calls == 0


def test_public_love_refuses_inexact_source_coordinate() -> None:
    from bijux_pollenomics_lra.models.configuration import LoveConfig
    from bijux_pollenomics_lra.resources.examples import load_love_example
    from bijux_pollenomics_lra.workflows.local import run_love

    local, regional, params, rings = load_love_example()
    local[local.columns[0]] = local[local.columns[0]].astype(object)
    local.iat[0, 0] = 2**53 + 1
    with pytest.raises(ValidationError, match="coordinate.*integer.*representable"):
        run_love(
            local,
            regional,
            params["ppes"],
            rings,
            LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2),
        )


@pytest.mark.parametrize("masked", [False, True])
def test_local_scalar_array_preserves_mask_semantics(masked: bool) -> None:
    value: Any = np.ma.array(3, mask=masked)
    if masked:
        with pytest.raises(ValidationError, match="masked"):
            sample_counts([0.5, value, 1], "local_pollen")
    else:
        counts, _, coordinate = sample_counts([0.5, value, 1], "local_pollen")
        np.testing.assert_array_equal(counts, [3, 1])
        assert coordinate == 0.5


def test_public_love_preserves_ordinary_unmasked_scalar_counts() -> None:
    from bijux_pollenomics_lra.models.configuration import LoveConfig
    from bijux_pollenomics_lra.resources.examples import load_love_example
    from bijux_pollenomics_lra.workflows.local import run_love

    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        retain_samples=True,
    )
    expected = run_love(local, regional, params["ppes"], rings, config)
    name = local.columns[1]
    local_any: Any = local
    count = int(local_any.iat[0, 1])
    local[name] = local[name].astype(object)
    local_any.iat[0, 1] = np.ma.array(count, mask=False)
    actual = run_love(local, regional, params["ppes"], rings, config)
    np.testing.assert_array_equal(actual.samples["cover"], expected.samples["cover"])


def test_unmasked_scalar_snapshot_refuses_opaque_value() -> None:
    opaque = OpaqueNumber()
    with pytest.raises(ValidationError, match="unsupported numeric scalar"):
        sample_counts([0, np.ma.array(opaque, dtype=object, mask=False), 1])
    assert opaque.calls == 0
