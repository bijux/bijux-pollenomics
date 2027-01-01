"""Versioned, type-preserving scientific input identity, separate from custody."""

from __future__ import annotations

from dataclasses import fields, is_dataclass
import hashlib
import json
import math
from typing import Any

import numpy as np
import pandas as pd

TYPED_IDENTITY_VERSION = "typed-scientific-input-v1"


class TypedIdentityError(TypeError):
    """Input cannot be represented by this typed identity version."""


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _dtype(dtype: object) -> str:
    if (
        isinstance(dtype, np.dtype)
        and dtype.fields is None
        and dtype.metadata is None
        and dtype.kind in "biufOUS"
    ):
        return dtype.name
    if isinstance(dtype, pd.StringDtype) and dtype.storage in {
        "python",
        "pyarrow",
        "pyarrow_numpy",
    }:
        # Preserve the v1 identity for equivalent pandas string values and axes.
        return "pandas-string-python"
    raise TypedIdentityError(f"unsupported typed identity dtype: {dtype}")


def _axis(value: pd.Index, active: set[int]) -> Any:
    if type(value) not in (pd.Index, pd.RangeIndex):
        raise TypedIdentityError("unsupported typed identity index")
    return [
        "range-index" if isinstance(value, pd.RangeIndex) else "index",
        _dtype(value.dtype),
        _typed(value.name, active),
        [_typed(item, active) for item in value.tolist()],
        [value.start, value.stop, value.step]
        if isinstance(value, pd.RangeIndex)
        else None,
    ]


def _typed(value: Any, active: set[int]) -> Any:
    if value is None:
        return ["none"]
    if value is pd.NA:
        return ["pandas-na"]
    if value is pd.NaT:
        return ["pandas-nat"]
    if isinstance(value, np.generic):
        dtype = _dtype(value.dtype)
        item = value.item()
        if isinstance(item, np.generic):
            raise TypedIdentityError(
                f"unsupported typed identity scalar dtype: {dtype}"
            )
        return ["numpy-scalar", dtype, _typed(item, active)]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", str(value)]
    if type(value) is float:
        return ["float", "nan" if math.isnan(value) else value.hex()]
    if type(value) is str:
        return ["str", value]
    if type(value) is bytes:
        return ["bytes", value.hex()]
    if np.ma.isMaskedArray(value):
        if type(value) is not np.ma.MaskedArray or np.ma.is_masked(value):
            raise TypedIdentityError("unsupported typed identity masked array")
        # Numeric consumers accept an entirely clear mask as the same values;
        # array subtype and fill metadata are not source-byte custody evidence.
        return _typed(np.asarray(value), active)
    if type(value) not in (
        list,
        tuple,
        dict,
        np.ndarray,
        pd.DataFrame,
        pd.Series,
    ) and not is_dataclass(value):
        raise TypedIdentityError(
            f"unsupported typed identity type: {type(value).__name__}"
        )
    identity = id(value)
    if identity in active:
        raise TypedIdentityError("unsupported cyclic typed identity")
    active.add(identity)
    try:
        if type(value) in (list, tuple):
            return [type(value).__name__, [_typed(item, active) for item in value]]
        if type(value) is dict:
            entries = [
                [_typed(key, active), _typed(item, active)]
                for key, item in value.items()
            ]
            entries.sort(key=lambda item: _json(item[0]))
            keys = [_json(item[0]) for item in entries]
            if len(keys) != len(set(keys)):
                raise TypedIdentityError(
                    "unsupported ambiguous typed identity mapping keys"
                )
            return ["mapping", entries]
        if type(value) is np.ndarray:
            return [
                "ndarray",
                _dtype(value.dtype),
                list(value.shape),
                [_typed(item, active) for item in value.ravel(order="C").tolist()],
            ]
        if type(value) is pd.DataFrame:
            if value.attrs:
                raise TypedIdentityError("unsupported typed identity DataFrame attrs")
            return [
                "dataframe",
                _axis(value.index, active),
                _axis(value.columns, active),
                [_dtype(dtype) for dtype in value.dtypes],
                [
                    [_typed(item, active) for item in row]
                    for row in value.to_numpy(dtype=object).tolist()
                ],
            ]
        if type(value) is pd.Series:
            if value.attrs:
                raise TypedIdentityError("unsupported typed identity Series attrs")
            return [
                "series",
                _typed(value.name, active),
                _axis(value.index, active),
                _dtype(value.dtype),
                [_typed(item, active) for item in value.tolist()],
            ]
        cls = type(value)
        if (
            cls.__module__ != "bijux_pollenomics_lra.models.publication"
            or cls.__qualname__ != "MultisiteRevealsInput"
        ):
            raise TypedIdentityError(
                f"unsupported typed identity dataclass: {cls.__name__}"
            )
        return [
            "dataclass",
            cls.__module__,
            cls.__qualname__,
            [
                [field.name, _typed(getattr(value, field.name), active)]
                for field in fields(value)
            ],
        ]
    finally:
        active.remove(identity)


def typed_canonical_json(value: Any) -> str:
    """Return version-bound canonical JSON; never fall back to object repr."""
    return _json([TYPED_IDENTITY_VERSION, _typed(value, set())])


def typed_axis_canonical_json(value: pd.Index) -> str:
    """Return the versioned typed identity of a supported ordered index."""
    return _json([TYPED_IDENTITY_VERSION, _axis(value, set())])


def typed_sha256_object(value: Any) -> str:
    """Hash typed value identity; this is not a hash of original source bytes."""
    return hashlib.sha256(typed_canonical_json(value).encode("utf-8")).hexdigest()
