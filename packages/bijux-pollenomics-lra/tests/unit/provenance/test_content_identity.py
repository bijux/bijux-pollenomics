"""Typed result identities must not conflate values serialized differently."""

from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.provenance.content_identity import content_sha256


def test_distinct_missing_value_and_string_do_not_collide() -> None:
    missing = pd.DataFrame({"x": pd.Series([np.nan], dtype=object)})
    text = pd.DataFrame({"x": pd.Series(["NaN"], dtype=object)})
    assert missing.to_csv(index=False) != text.to_csv(index=False)
    assert content_sha256(missing) != content_sha256(text)


def test_typed_axis_values_and_signed_zero_are_distinct() -> None:
    number = pd.DataFrame([[1.0]], index=pd.Index([1], dtype=object))
    text = pd.DataFrame([[1.0]], index=pd.Index(["1"], dtype=object))
    assert content_sha256(number) != content_sha256(text)
    assert content_sha256(np.array([-0.0])) != content_sha256(np.array([0.0]))


def test_empty_array_axes_remain_distinct() -> None:
    assert content_sha256(np.empty((0, 3))) != content_sha256(np.empty((2, 0)))


def test_unknown_values_and_cycles_refuse() -> None:
    with pytest.raises(TypeError, match="Unsupported"):
        content_sha256(object())
    cyclic: list[object] = []
    cyclic.append(cyclic)
    with pytest.raises(TypeError, match="Cyclic"):
        content_sha256(cyclic)
    frame = pd.DataFrame({"x": [None]}, dtype=object)
    cast(Any, frame.at)[0, "x"] = frame
    with pytest.raises(TypeError, match="Cyclic"):
        content_sha256(frame)


def test_multiindex_is_distinct_from_tuple_object_index() -> None:
    multi = pd.MultiIndex.from_tuples([("a",), ("b",)])
    labels = np.empty(2, dtype=object)
    labels[:] = [("a",), ("b",)]
    plain = pd.Index(labels, tupleize_cols=False)
    left = pd.DataFrame({"x": [1, 2]}, index=multi)
    right = pd.DataFrame({"x": [1, 2]}, index=plain)
    assert left.to_csv() != right.to_csv()
    assert content_sha256(left) != content_sha256(right)


def test_mutable_object_cells_are_not_treated_as_owned_snapshots() -> None:
    frame = pd.DataFrame({"x": [[1]]})
    with pytest.raises(TypeError, match="Mutable object cells"):
        content_sha256(frame)


def test_numpy_scalar_subclass_is_not_treated_as_immutable() -> None:
    class MutableScalar(np.float64):
        label: str

        def __str__(self) -> str:
            return self.label

    value = MutableScalar(1.0)
    value.label = "before"
    frame = pd.DataFrame({"x": pd.Series([value], dtype=object)})
    with pytest.raises(TypeError, match="Mutable object cells"):
        content_sha256(frame)
