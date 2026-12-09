"""Bounded ownership of recognized uncertainty source containers."""

from __future__ import annotations

from typing import Any, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError


def _snapshot_uncertainty(value: object, shape: tuple[int, ...]) -> tuple[object, bool]:
    """Detach known containers within a bounded, cycle-aware traversal."""
    known = (
        list,
        tuple,
        np.ndarray,
        np.ma.MaskedArray,
        pd.Series,
        pd.DataFrame,
        pd.Index,
        pd.arrays.NumpyExtensionArray,
    )
    if type(value) not in known:
        return value, False
    if type(value) in (list, tuple):
        if len(cast(Any, value)) != shape[0]:
            return value, False
    elif getattr(value, "shape", None) != shape:
        return value, False

    remaining = max(1024, int(np.prod(shape)) * 64)
    remaining_bytes = remaining * 8
    active: set[int] = set()

    def detach(item: object, depth: int) -> object:
        nonlocal remaining, remaining_bytes
        remaining -= 1
        if remaining < 0 or depth > 64:
            raise ValidationError(
                "Uncertainty source exceeds snapshot traversal budget"
            )
        if type(item) not in known:
            return item
        identity = id(item)
        if identity in active:
            raise ValidationError("Uncertainty source contains a cycle")
        active.add(identity)
        known_item = cast(Any, item)
        try:
            if type(item) in (list, tuple):
                children = [detach(child, depth + 1) for child in known_item]
                return children if type(item) is list else tuple(children)
            if type(item) in (pd.Series, pd.DataFrame):
                usage = known_item.memory_usage(index=False, deep=False)
                byte_count = (
                    int(usage.sum()) if isinstance(usage, pd.Series) else int(usage)
                )
            else:
                byte_count = int(known_item.nbytes)
            remaining_bytes -= byte_count
            if remaining_bytes < 0:
                raise ValidationError(
                    "Uncertainty source exceeds snapshot traversal budget"
                )
            if type(item) in (
                pd.Series,
                pd.DataFrame,
                pd.Index,
                pd.arrays.NumpyExtensionArray,
            ):
                array = known_item.to_numpy(copy=True)
            else:
                array = known_item.copy()
            if array.dtype.kind == "O":
                cells = array.data if type(array) is np.ma.MaskedArray else array
                for index in np.ndindex(array.shape):
                    cells[index] = detach(cells[index], depth + 1)
            return array
        finally:
            active.remove(identity)

    return detach(value, 0), True
