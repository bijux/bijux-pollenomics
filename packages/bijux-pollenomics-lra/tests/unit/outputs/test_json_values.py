"""Check finite JSON values without changing scientific identity encodings."""

import json
import math

import numpy as np
import pytest

from bijux_pollenomics_lra.outputs.json_values import encode_json


def _strict(raw: str) -> object:
    def reject(value: str) -> None:
        raise ValueError(value)

    return json.loads(raw, parse_constant=reject)


def test_native_and_numpy_values_are_captured_without_string_coercion() -> None:
    shared: list[object] = ["å", None]
    payload = {
        "native": [None, True, 7, 1.5, shared, shared],
        "numpy": [
            np.bool_(True),
            np.uint64(2**64 - 1),
            np.float16(0.1),
            np.float32(0.1),
            np.str_("å"),
        ],
    }
    decoded = _strict(encode_json(payload))
    assert isinstance(decoded, dict)
    assert decoded["native"] == [None, True, 7, 1.5, ["å", None], ["å", None]]
    assert decoded["numpy"] == [
        True,
        2**64 - 1,
        float(np.float16(0.1)),
        float(np.float32(0.1)),
        "å",
    ]


def test_numpy_array_values_and_scalar_shape_are_explicit() -> None:
    array = np.array([[1.5, -0.0], [2.0, 3.0]], dtype=">f8")
    decoded = _strict(
        encode_json(
            {
                "array": array,
                "scalar": np.array(np.float32(0.1)),
                "empty": np.array([], dtype=float),
            }
        )
    )
    assert isinstance(decoded, dict)
    assert decoded["array"] == [[1.5, -0.0], [2.0, 3.0]]
    assert math.copysign(1.0, decoded["array"][0][1]) == -1.0
    assert decoded["scalar"] == float(np.float32(0.1))
    assert decoded["empty"] == []


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        np.float32("nan"),
        np.array([1.0, np.inf]),
    ],
)
def test_nonfinite_numbers_refuse_recursively(value: object) -> None:
    with pytest.raises(ValueError, match="finite"):
        encode_json({"nested": [value]})


@pytest.mark.parametrize("key", [1, True, np.str_("name")])
def test_mapping_keys_are_exact_native_strings(key: object) -> None:
    with pytest.raises(TypeError, match="keys must be strings"):
        encode_json({key: "value"})


def test_cycles_refuse_but_shared_acyclic_values_are_accepted() -> None:
    value: list[object] = []
    value.append(value)
    with pytest.raises(ValueError, match="Cyclic"):
        encode_json(value)
    child: list[object] = [1]
    assert _strict(encode_json([child, child])) == [[1], [1]]


@pytest.mark.parametrize(
    "value",
    [
        object(),
        {1, 2},
        np.array([object()], dtype=object),
        np.array([1 + 2j]),
        np.ma.array([1], mask=[False]),
        np.array([], dtype=float).reshape(0, 2),
        "\ud800",
        {"\ud800": 1},
    ],
)
def test_unsupported_or_unencodable_values_refuse(value: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        encode_json(value)


def test_extended_numpy_float_is_not_silently_narrowed() -> None:
    if np.dtype(np.longdouble).itemsize <= 8:
        pytest.skip("NumPy longdouble is not extended on this platform")
    with pytest.raises(TypeError, match="dtype"):
        encode_json(np.longdouble("0.10000000000000000001"))
