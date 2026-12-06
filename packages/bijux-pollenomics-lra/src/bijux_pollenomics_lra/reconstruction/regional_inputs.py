"""Preserve source pollen values while validating regional numerical inputs."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.validation import _float_array, finite_number


def _pollen_float_array(value: object, *, skip_first: bool = False) -> np.ndarray:
    """Refuse detectable source pollen values lost to binary64 zero.

    Opaque custom numeric objects and already-rounded arrays cannot establish
    their original values and retain their prior conversion behavior.
    """
    converted = _float_array(value, "pollen")
    if type(value) not in (list, tuple, np.ndarray, pd.Series, pd.DataFrame):
        return converted
    if (
        type(value) is np.ndarray
        and value.dtype.kind in "fiu"
        and value.dtype.itemsize <= 8
    ):
        return converted
    flattened = converted.reshape(-1)
    if not np.any(flattened[1:] == 0 if skip_first else flattened == 0):
        return converted
    for index, item in enumerate(_pollen_source_values(value)):
        if skip_first and index == 0:
            continue
        if (
            isinstance(item, (str, bytes, Decimal, Fraction, np.floating))
            and (
                type(item) in (str, bytes, np.str_, np.bytes_, Decimal, Fraction)
                or isinstance(item, np.floating)
                and type(item) is item.dtype.type
            )
            and float(item) == 0
        ):
            finite_number(item, "pollen")
    return converted


def _pollen_source_values(value: object) -> Iterator[object]:
    """Inspect ordinary containers without repeating opaque conversion protocols."""
    pending: list[Iterator[object]] = [iter((value,))]
    while pending:
        try:
            item = next(pending[-1])
        except StopIteration:
            pending.pop()
            continue
        if isinstance(item, (list, tuple)) and type(item) in (list, tuple):
            pending.append(iter(item))
        elif isinstance(item, np.ndarray) and type(item) is np.ndarray:
            pending.append(iter(item.flat))
        elif isinstance(item, (pd.Series, pd.DataFrame)) and type(item) in (
            pd.Series,
            pd.DataFrame,
        ):
            pending.append(iter(item.to_numpy(dtype=object).flat))
        else:
            yield item
