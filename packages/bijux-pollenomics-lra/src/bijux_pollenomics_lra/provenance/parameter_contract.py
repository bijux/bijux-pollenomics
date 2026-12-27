"""Finite, string-keyed parameter declarations for run provenance."""

from __future__ import annotations

from collections.abc import Mapping
import math
from typing import Any, cast

import numpy as np

PARAMETER_DOMAIN = "finite-string-keyed-json-v1"


def capture_parameters(parameters: Mapping[str, Any]) -> dict[str, Any]:
    """Capture the exact supported mapping view before legacy serialization.

    Lists and tuples have the same legacy sequence meaning. Finite NumPy scalar
    values use their ordinary Python value. Scientific input arrays retain their
    separate, versioned typed-input identity and are not parameter declarations.
    """
    if not isinstance(parameters, Mapping):
        raise TypeError("Manifest parameters must be a mapping")
    return cast(dict[str, Any], _value(parameters, set()))


def _text(value: str) -> str:
    """Require strings that the preserved UTF-8 identity encoding can emit."""
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("Manifest parameter strings must be UTF-8") from exc
    return value


def _value(value: Any, active: set[int]) -> Any:
    if value is None or type(value) in (bool, int):
        return value
    if type(value) is str:
        return _text(value)
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("Nonfinite manifest parameter")
        return value
    if isinstance(value, np.generic):
        scalar = value.item()
        if isinstance(scalar, np.generic):
            raise TypeError("Unsupported extended manifest parameter scalar")
        return _value(scalar, active)
    if not isinstance(value, (Mapping, list, tuple)):
        raise TypeError(f"Unsupported manifest parameter type: {type(value).__name__}")
    identity = id(value)
    if identity in active:
        raise ValueError("Unsupported cyclic parameter declaration")
    active.add(identity)
    try:
        if isinstance(value, Mapping):
            result: dict[str, Any] = {}
            for key, item in value.items():
                if type(key) is not str:
                    raise TypeError("Manifest parameter mapping keys must be strings")
                if key in result:
                    raise ValueError("Duplicate manifest parameter key")
                result[_text(key)] = _value(item, active)
            return result
        return [_value(item, active) for item in value]
    finally:
        active.remove(identity)
