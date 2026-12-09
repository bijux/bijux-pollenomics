"""Validate REVEALS source pollen and pollen-productivity inputs."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.uncertainty_source import _snapshot_uncertainty
from bijux_pollenomics_lra.models.validation import (
    _float_array,
    _refuse_lost_pollen_support,
    _reject_masked_values,
    finite_number,
    matrix,
    vector,
)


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


def _inspect_ppe_errors(values: object) -> None:
    """Refuse lost source support with the public validation error contract."""
    _reject_masked_values(values, "ppe.error")
    try:
        _refuse_lost_pollen_support(values, "ppe.error")
    except (TypeError, ValueError, OverflowError) as error:
        if isinstance(error, ValidationError):
            raise
        raise ValidationError(
            "ppe.error must contain numeric values representable as floats"
        ) from error


def _normalise_ppe_table(ppes: object, taxon_count: int) -> pd.DataFrame:
    original_errors: Iterable[object] | None = None
    if isinstance(ppes, pd.DataFrame):
        table = ppes.copy(deep=True)
        table.columns = [str(column).strip().lower() for column in table.columns]
        if not {"ppe", "ppe.error"} <= set(table.columns):
            raise ValidationError("ppes must contain ppe and ppe.error columns")
        table = table[["ppe", "ppe.error"]]
        if type(ppes) is pd.DataFrame:
            snapshot, inspectable = _snapshot_uncertainty(
                table["ppe.error"], (len(table),)
            )
            if inspectable:
                if not isinstance(snapshot, np.ndarray):
                    raise ValidationError("PPE uncertainty snapshot is not an array")
                _inspect_ppe_errors(snapshot)
                table["ppe.error"] = snapshot
                original_errors = table["ppe.error"]
    else:
        if (
            isinstance(ppes, np.ndarray)
            and type(ppes) in (np.ndarray, np.ma.MaskedArray)
            and ppes.ndim == 2
        ):
            shape = ppes.shape
        elif isinstance(ppes, (list, tuple)) and type(ppes) in (list, tuple):
            widths = [
                len(row)
                for row in ppes
                if type(row) in (list, tuple, pd.Series, np.ndarray, np.ma.MaskedArray)
                and not (isinstance(row, np.ndarray) and row.ndim == 0)
            ]
            shape = (taxon_count, max(widths, default=2))
        else:
            shape = (taxon_count, 2)
        snapshot, inspectable = _snapshot_uncertainty(ppes, shape)
        admitted = snapshot if inspectable else ppes
        if (
            isinstance(admitted, np.ndarray)
            and type(admitted) in (np.ndarray, np.ma.MaskedArray)
            and admitted.ndim == 2
            and admitted.shape[1] >= 2
        ):
            original_errors = admitted[:, 1]
        elif isinstance(admitted, (list, tuple)) and type(admitted) in (list, tuple):
            original_errors = [
                row.iloc[1]
                if isinstance(row, pd.Series)
                and type(row) is pd.Series
                and len(row) >= 2
                else row[1]
                if isinstance(row, (list, tuple, np.ndarray))
                and type(row) in (list, tuple, np.ndarray, np.ma.MaskedArray)
                and len(row) >= 2
                else None
                for row in admitted
            ]
        if inspectable and original_errors is not None:
            _inspect_ppe_errors(original_errors)
        values = matrix(admitted, "ppes")
        if values.shape[1] < 2:
            raise ValidationError("ppes must contain mean and error columns")
        table = pd.DataFrame(values[:, :2], columns=["ppe", "ppe.error"])
    if len(table) != taxon_count:
        raise ValidationError("PPE and pollen taxon dimensions disagree")
    vector(table["ppe"], "ppe", positive=True)
    converted_errors = vector(table["ppe.error"], "ppe.error", nonnegative=True)
    if original_errors is not None:
        for original, converted in zip(original_errors, converted_errors, strict=True):
            if converted == 0 and (
                type(original) in (str, bytes, np.str_, np.bytes_, Decimal, Fraction)
                or isinstance(original, np.floating)
                and type(original) is original.dtype.type
            ):
                finite_number(original, "ppe.error")
    return table
