"""Finite value-oriented JSON for auxiliary and diagnostic artifacts.

Native UTF-8 strings, finite numbers, booleans, null, string-keyed mappings
and acyclic lists/tuples are represented as their JSON values. Supported NumPy
scalars and arrays use those same values: dtype stays in the separate typed
computation identity, not this JSON. Zero-dimensional arrays become scalars;
empty arrays with more than one dimension refuse because JSON cannot preserve
their shape. Extended floats, masked arrays and unsupported dtypes refuse.
JSON integers are exact for Python's strict reader, not a guarantee that every
other language represents them without loss.
"""

from __future__ import annotations

from collections.abc import Mapping
import json
import math
from typing import Any

import numpy as np


def _text(value: str) -> str:
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("Auxiliary JSON strings must be UTF-8") from error
    return value


def _numpy_dtype(dtype: np.dtype[Any]) -> None:
    if (
        dtype.fields is not None
        or dtype.metadata is not None
        or dtype.kind not in "biufU"
        or (dtype.kind == "f" and dtype.itemsize > 8)
    ):
        raise TypeError("Unsupported auxiliary JSON NumPy dtype")


def _value(value: Any, active: set[int]) -> Any:
    if value is None or type(value) in (bool, int):
        return value
    if type(value) is str:
        return _text(value)
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("Auxiliary JSON numbers must be finite")
        return value
    if isinstance(value, np.generic):
        if type(value) is not value.dtype.type:
            raise TypeError("Unsupported auxiliary JSON NumPy scalar")
        _numpy_dtype(value.dtype)
        scalar = value.item()
        if isinstance(scalar, np.generic):
            raise TypeError("Unsupported auxiliary JSON NumPy scalar")
        return _value(scalar, active)
    if type(value) is np.ndarray:
        _numpy_dtype(value.dtype)
        if value.size == 0 and value.ndim > 1:
            raise ValueError("Empty multidimensional arrays lose JSON shape")
        return _value(value.tolist(), active)
    if not isinstance(value, Mapping) and type(value) not in (list, tuple):
        raise TypeError(f"Unsupported auxiliary JSON value: {type(value).__name__}")
    identity = id(value)
    if identity in active:
        raise ValueError("Cyclic auxiliary JSON value")
    active.add(identity)
    try:
        if isinstance(value, Mapping):
            result: dict[str, Any] = {}
            for key, item in value.items():
                if type(key) is not str:
                    raise TypeError("Auxiliary JSON mapping keys must be strings")
                key = _text(key)
                if key in result:
                    raise ValueError("Duplicate auxiliary JSON mapping key")
                result[key] = _value(item, active)
            return result
        return [_value(item, active) for item in value]
    finally:
        active.remove(identity)


def capture_json(value: object) -> Any:
    """Own the supported JSON-value projection without coercing unknown types."""
    return _value(value, set())


def encode_json(value: object) -> str:
    """Capture supported values once and serialize as finite JSON text."""
    return json.dumps(capture_json(value), indent=2, allow_nan=False) + "\n"
