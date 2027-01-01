"""Typed scientific identities do not collapse distinct input representations."""

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.provenance.manifest import build_manifest
from bijux_pollenomics_lra.provenance.typed_identity import typed_sha256_object


@pytest.mark.parametrize(
    "left,right",
    [
        (0, "0"),
        (False, 0),
        (np.int64(0), 0),
        ([0], (0,)),
        (0.0, -0.0),
        (float("nan"), "NaN"),
        (None, pd.NA),
        (pd.DataFrame({"a": [1]}, index=[0]), pd.DataFrame({"a": [1]}, index=["0"])),
        (np.array([1], dtype="int32"), np.array([1], dtype="int64")),
        (
            pd.DataFrame(index=pd.RangeIndex(0, 0)),
            pd.DataFrame(index=pd.RangeIndex(5, 5)),
        ),
    ],
)
def test_distinct_supported_values_have_distinct_identities(
    left: object, right: object
) -> None:
    assert typed_sha256_object(left) != typed_sha256_object(right)


def test_colliding_stringified_keys_preserve_both_values_and_order_independence() -> (
    None
):
    first = {0: "observed", "0": "modeled"}
    second = {"0": "modeled", 0: "observed"}
    assert typed_sha256_object(first) == typed_sha256_object(second)
    assert typed_sha256_object(first) != typed_sha256_object({"0": "modeled"})


def test_versioned_identity_golden_digest() -> None:
    assert typed_sha256_object({"x": [0, -0.0, None]}) == (
        "c62071fc4dc463c2004b348f90106805de7e7a3ac2c9b35db3ad25485473991b"
    )


def test_object_with_custom_repr_is_refused() -> None:
    with pytest.raises(TypeError, match="unsupported"):
        typed_sha256_object(object())


def test_ambiguous_nan_mapping_keys_and_cycles_are_refused() -> None:
    with pytest.raises(TypeError, match="ambiguous"):
        typed_sha256_object({float("nan"): 1, float("nan"): 2})
    cyclic: list[object] = []
    cyclic.append(cyclic)
    with pytest.raises(TypeError, match="cyclic"):
        typed_sha256_object(cyclic)


def test_byte_order_is_value_normalized_and_bytes_are_distinct_from_text() -> None:
    assert typed_sha256_object(np.array([1.25], dtype="<f8")) == typed_sha256_object(
        np.array([1.25], dtype=">f8")
    )
    assert typed_sha256_object(np.array([b"a"], dtype="S1")) != typed_sha256_object(
        np.array(["a"], dtype="U1")
    )


@pytest.mark.parametrize("mask", [np.ma.nomask, False, [False, False]])
def test_all_false_mask_has_same_typed_value_identity(mask: object) -> None:
    values = np.array([1.0, -0.0], dtype=np.float64)
    masked = np.ma.array(values, mask=mask, fill_value=99.0)
    np.testing.assert_array_equal(np.asarray(masked), values)
    assert sha256_object(masked) == sha256_object(values)
    assert typed_sha256_object(masked) == typed_sha256_object(values)
    masked.fill_value = -99.0
    assert typed_sha256_object(masked) == typed_sha256_object(values)
    assert typed_sha256_object([masked]) == typed_sha256_object([values])


def test_unmasked_zero_dimensional_array_retains_array_shape_identity() -> None:
    scalar_array = np.array(42)
    assert typed_sha256_object(
        np.ma.array(scalar_array, mask=False)
    ) == typed_sha256_object(scalar_array)
    assert typed_sha256_object(scalar_array) != typed_sha256_object(42)


def test_true_mask_and_masked_subclass_are_refused() -> None:
    class CustomMaskedArray(np.ma.MaskedArray):
        pass

    values = np.array([1.0, 2.0])
    with pytest.raises(TypeError, match="masked"):
        typed_sha256_object(np.ma.array(values, mask=[False, True]))
    with pytest.raises(TypeError, match="masked"):
        typed_sha256_object([np.ma.array(values, mask=[False, True])])
    with pytest.raises(TypeError, match="masked"):
        typed_sha256_object(np.ma.masked)
    with pytest.raises(TypeError, match="masked"):
        typed_sha256_object(np.ma.array(values, mask=False).view(CustomMaskedArray))


def test_all_false_mask_does_not_erase_dtype_metadata() -> None:
    values = np.array([1.0], dtype=np.dtype("f8", metadata={"unit": "m"}))
    with pytest.raises(TypeError, match="dtype"):
        typed_sha256_object(np.ma.array(values, mask=False))


def test_dtype_metadata_is_refused_instead_of_losing_units() -> None:
    values = np.array([1.0], dtype=np.dtype("f8", metadata={"unit": "m"}))
    with pytest.raises(TypeError, match="unsupported.*dtype"):
        typed_sha256_object(values)


@pytest.mark.parametrize("value", [pd.DataFrame({"a": [1]}), pd.Series([1])])
def test_pandas_attrs_are_refused_instead_of_losing_units(
    value: pd.DataFrame | pd.Series,
) -> None:
    value.attrs["unit"] = "m"
    with pytest.raises(TypeError, match="unsupported.*attrs"):
        typed_sha256_object(value)


def test_new_manifest_preserves_legacy_digest_and_records_typed_identity() -> None:
    first = build_manifest(
        "test",
        {},
        {"table": pd.DataFrame({"a": [1]}, index=[0])},
        stochastic=False,
        seed=None,
    )
    second = build_manifest(
        "test",
        {},
        {"table": pd.DataFrame({"a": [1]}, index=["0"])},
        stochastic=False,
        seed=None,
    )
    assert first.inputs == second.inputs
    one = first.parameters["typed_input_identity"]
    two = second.parameters["typed_input_identity"]
    assert one["version"] == "typed-scientific-input-v1"
    assert one["digests"]["table"] != two["digests"]["table"]


def test_manifest_records_identity_refusal_without_fake_digest() -> None:
    manifest = build_manifest(
        "test", {}, {"input": object()}, stochastic=False, seed=None
    )
    identity = manifest.parameters["typed_input_identity"]
    assert "input" not in identity["digests"]
    assert "unsupported" in identity["refusals"]["input"]


def test_manifest_does_not_hide_unexpected_encoder_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.provenance import manifest as provenance

    def broken(_value: object) -> str:
        raise TypeError("encoder bug")

    monkeypatch.setattr(provenance, "typed_sha256_object", broken)
    with pytest.raises(TypeError, match="encoder bug"):
        build_manifest("test", {}, {"input": 42}, stochastic=False, seed=None)


def test_string_storage_backend_does_not_change_typed_identity() -> None:
    pytest.importorskip("pyarrow")
    python = pd.Series(
        ["a", "b"],
        index=pd.Index(["x", "y"], dtype="string[python]"),
        dtype="string[python]",
    )
    arrow = pd.Series(
        ["a", "b"],
        index=pd.Index(["x", "y"], dtype="string[pyarrow]"),
        dtype="string[pyarrow]",
    )
    assert typed_sha256_object(python) == typed_sha256_object(arrow)
    assert typed_sha256_object(python.to_frame()) == typed_sha256_object(
        arrow.to_frame()
    )
    assert typed_sha256_object(arrow) != typed_sha256_object(arrow.iloc[::-1])
    assert typed_sha256_object(arrow) != typed_sha256_object(arrow.replace("a", "c"))


def test_string_storage_preserves_missing_value_identity() -> None:
    pytest.importorskip("pyarrow")
    python = pd.Series(["a", None], dtype="string[python]")
    arrow = pd.Series(["a", None], dtype="string[pyarrow]")
    assert typed_sha256_object(python) == typed_sha256_object(arrow)
    assert typed_sha256_object(arrow) != typed_sha256_object(
        pd.Series(["a", "b"], dtype="string[pyarrow]")
    )
