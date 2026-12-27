"""Finite, string-keyed parameter declarations for run provenance."""

from __future__ import annotations

from collections.abc import Mapping
import math
from typing import Any

import numpy as np

PARAMETER_DOMAIN = "finite-string-keyed-json-v1"


def validate_parameters(parameters: Mapping[str, Any]) -> None:
    """Refuse ambiguous keys and values outside the declared parameter domain.

    Lists and tuples have the same legacy sequence meaning. Finite NumPy scalar
    values use their ordinary Python value. Scientific input arrays retain their
    separate, versioned typed-input identity and are not parameter declarations.
    """
    if not isinstance(parameters, Mapping):
        raise TypeError("Manifest parameters must be a mapping")
    _value(parameters, set())


def _value(value: Any, active: set[int]) -> None:
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("Nonfinite manifest parameter")
        return
    if isinstance(value, np.generic):
        scalar = value.item()
        if isinstance(scalar, np.generic):
            raise TypeError("Unsupported extended manifest parameter scalar")
        _value(scalar, active)
        return
    if not isinstance(value, (Mapping, list, tuple)):
        raise TypeError(f"Unsupported manifest parameter type: {type(value).__name__}")
    identity = id(value)
    if identity in active:
        raise ValueError("Unsupported cyclic parameter declaration")
    active.add(identity)
    try:
        if isinstance(value, Mapping):
            for key, item in value.items():
                if type(key) is not str:
                    raise TypeError("Manifest parameter mapping keys must be strings")
                _value(item, active)
        else:
            for item in value:
                _value(item, active)
    finally:
        active.remove(identity)
