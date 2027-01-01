"""Bounded operation-owned REVEALS inputs for callers choosing capture."""

from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from dataclasses import fields
from decimal import Decimal
from fractions import Fraction
from typing import Any, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.configuration import RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError


def _immutable_scalar(value: object) -> bool:
    if type(value) in (str, int, float, bool, type(None)):
        return True
    if isinstance(value, np.generic):
        return type(value) is value.dtype.type and value.dtype.kind in "biufSU"
    if type(value) is tuple:
        return all(_immutable_scalar(item) for item in value)
    return False


def _axis(axis: pd.Index) -> pd.Index:
    if type(axis) not in (pd.Index, pd.RangeIndex):
        raise ValidationError("REVEALS snapshot requires a plain or range index")
    if not _immutable_scalar(axis.name) or not all(
        _immutable_scalar(item) for item in axis
    ):
        raise ValidationError("REVEALS snapshot requires immutable axis labels")
    if isinstance(axis, pd.RangeIndex):
        return pd.RangeIndex(axis.start, axis.stop, axis.step, name=axis.name)
    return axis.copy(deep=True)


def _frame(value: pd.DataFrame) -> pd.DataFrame:
    if type(value) is not pd.DataFrame:
        raise ValidationError("REVEALS snapshot requires ordinary DataFrames")
    for dtype in value.dtypes:
        if type(dtype) is pd.StringDtype and dtype.storage in {
            "python",
            "pyarrow",
            "pyarrow_numpy",
        }:
            continue
        if not isinstance(dtype, np.dtype) or dtype.kind not in "biufO":
            raise ValidationError(
                "REVEALS snapshot requires ordinary numeric or object columns"
            )
    for position, dtype in enumerate(value.dtypes):
        if (dtype.kind == "O" or isinstance(dtype, pd.StringDtype)) and any(
            not _immutable_scalar(item) for item in value.iloc[:, position]
        ):
            raise ValidationError("REVEALS snapshot requires immutable object cells")
    index, columns = _axis(value.index), _axis(value.columns)
    captured = value.copy(deep=True)
    captured.index, captured.columns = index, columns
    return captured


def _copy_value(value: Any, active: set[int] | None = None) -> Any:
    if _immutable_scalar(value):
        return value
    if type(value) is np.ndarray:
        if value.dtype.kind not in "biufSU":
            raise ValidationError(
                "REVEALS snapshot requires ordinary numeric draw arrays"
            )
        return value.copy(order="K")
    if type(value) in (list, tuple):
        active = set() if active is None else active
        if id(value) in active:
            raise ValidationError("REVEALS snapshot refuses cyclic inputs")
        active.add(id(value))
        items = [_copy_value(item, active) for item in value]
        active.remove(id(value))
        return items if type(value) is list else tuple(items)
    raise ValidationError("REVEALS snapshot requires supported input values")


def reject_capture_metadata(
    frames: tuple[object, ...], values: tuple[object, ...]
) -> None:
    """Refuse metadata whose owned, lossless copy is outside the snapshot contract."""
    for frame in frames:
        if type(frame) is pd.DataFrame and (
            frame.attrs
            or any(
                getattr(dtype, "metadata", None) is not None
                for dtype in (*frame.dtypes, frame.index.dtype, frame.columns.dtype)
            )
        ):
            raise ValidationError("LRA snapshot refuses DataFrame or dtype metadata")
    pending = list(values)
    visited: set[int] = set()
    while pending:
        value = pending.pop()
        if isinstance(value, np.ndarray) and value.dtype.metadata is not None:
            raise ValidationError("LRA snapshot refuses array dtype metadata")
        if type(value) in (list, tuple) and id(value) not in visited:
            visited.add(id(value))
            pending.extend(cast(Iterable[object], value))


def capture_reveals_inputs(
    pollen: pd.DataFrame,
    params: pd.DataFrame,
    config: RevealsConfig,
    ppe_draws: object | None,
    pollen_draws: object | None,
) -> tuple[pd.DataFrame, pd.DataFrame, RevealsConfig, object | None, object | None]:
    """Copy supported inputs before use; sequential capture is not atomic."""
    if type(config) is not RevealsConfig:
        raise ValidationError("REVEALS snapshot requires an ordinary RevealsConfig")
    if any(
        not _immutable_scalar(getattr(config, field.name))
        for field in fields(config)
        if field.name != "seed"
    ):
        raise ValidationError(
            "REVEALS snapshot requires immutable configuration values"
        )
    captured_seed = _copy_value(config.seed)
    captured_config = deepcopy(config)
    object.__setattr__(captured_config, "seed", captured_seed)
    return (
        _frame(pollen),
        _frame(params),
        captured_config,
        _copy_value(ppe_draws),
        _copy_value(pollen_draws),
    )


def capture_labelled_draw_pairs(
    pollen_draws: object, ppe_draws: object
) -> tuple[object, object, bool]:
    """Capture paired labelled frames without treating caller attrs as inputs.

    Axes and values are copied sequentially, not as an atomic observation.
    The owned frames are validated and consumed by the reconstruction.
    """

    def labelled(value: object) -> bool:
        return bool(
            isinstance(value, (list, tuple))
            and value
            and all(isinstance(item, pd.DataFrame) for item in value)
        )

    if not (labelled(pollen_draws) and labelled(ppe_draws)):
        return pollen_draws, ppe_draws, False

    def capture(value: object, *, pollen: bool) -> object:
        from bijux_pollenomics_lra.models.validation import _float_array
        from bijux_pollenomics_lra.reconstruction.regional_inputs import (
            _pollen_float_array,
        )

        assert isinstance(value, (list, tuple))
        frames = []
        for item in value:
            assert isinstance(item, pd.DataFrame)
            index, columns = item.index.copy(deep=True), item.columns.copy(deep=True)
            values = (
                item.to_numpy(dtype=object, copy=True)
                if type(item) is pd.DataFrame
                else np.asarray(item).copy()
            )
            frame = pd.DataFrame(values, index=index, columns=columns)
            numeric = (
                _pollen_float_array(frame)
                if pollen
                else _float_array(frame, "ppe_draws")
            )
            frames.append(pd.DataFrame(numeric.copy(), index=index, columns=columns))
        return tuple(frames) if isinstance(value, tuple) else frames

    return capture(pollen_draws, pollen=True), capture(ppe_draws, pollen=False), True


def capture_positional_draw_pairs(
    pollen_draws: object, ppe_draws: object
) -> tuple[object, object, bool]:
    """Copy supported positional pairs before reconstruction and provenance.

    Copies are sequential and do not authenticate the caller's source.
    Labelled and mixed containers remain subject to the existing axis checks.
    """
    if pollen_draws is None or ppe_draws is None:
        return pollen_draws, ppe_draws, False

    def contains_frame(value: object) -> bool:
        pending = [value]
        visited: set[int] = set()
        while pending:
            item = pending.pop()
            if isinstance(item, (pd.DataFrame, pd.Series)):
                return True
            if type(item) in (list, tuple) and id(item) not in visited:
                visited.add(id(item))
                pending.extend(cast(Iterable[object], item))
        return False

    if contains_frame(pollen_draws) or contains_frame(ppe_draws):
        return pollen_draws, ppe_draws, False

    def copy_positional(value: object, active: set[int]) -> object:
        if type(value) is np.ndarray and value.dtype.kind == "O":
            if value.dtype.metadata is not None or not all(
                _immutable_scalar(item) or type(item) in (Decimal, Fraction)
                for item in value.flat
            ):
                raise ValidationError(
                    "Paired positional draws require immutable scalar cells"
                )
            return value.copy(order="K")
        if type(value) in (list, tuple):
            if id(value) in active:
                raise ValidationError("Paired positional draws refuse cyclic inputs")
            active.add(id(value))
            items = [
                copy_positional(item, active) for item in cast(Iterable[object], value)
            ]
            active.remove(id(value))
            return items if type(value) is list else tuple(items)
        if type(value) in (Decimal, Fraction):
            return value
        return _copy_value(value)

    return copy_positional(pollen_draws, set()), copy_positional(ppe_draws, set()), True


def capture_reveals_sample_frame(pollen: pd.DataFrame) -> pd.DataFrame:
    """Own sample labels and counts used with the captured repeat pairs."""
    if type(pollen) is not pd.DataFrame:
        raise ValidationError(
            "Paired REVEALS draws require an ordinary pollen DataFrame"
        )
    return _frame(pollen)
