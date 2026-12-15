"""Validate and align explicit labeled scientific input axes."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Any, cast

import numpy as np
import pandas as pd

from .errors import ValidationError


def reject_embedded_labels(
    value: object, *, name: str, allowed_root: tuple[type, ...] = ()
) -> None:
    """Refuse labeled objects inside positional containers before conversion."""
    stack: list[Iterator[object]] = [iter((value,))]
    visited: set[int] = set()
    root = True
    while stack:
        try:
            item = next(stack[-1])
        except StopIteration:
            stack.pop()
            continue
        is_root, root = root, False
        if isinstance(item, (pd.DataFrame, pd.Series, pd.Index)):
            if not is_root or not isinstance(item, allowed_root):
                raise ValidationError(f"{name} contains unsupported nested labels")
            item = cast(Any, item).to_numpy(dtype=object, copy=True)
        if item is np.ma.masked:
            raise ValidationError(f"{name} contains masked values")
        if isinstance(item, np.ndarray):
            if type(item) not in (np.ndarray, np.ma.MaskedArray):
                raise ValidationError(
                    f"{name} has an unsupported opaque array-like label source"
                )
            if not item.dtype.hasobject or id(item) in visited:
                continue
            visited.add(id(item))
            stack.append(iter(item.flat))
        elif isinstance(item, pd.api.extensions.ExtensionArray):
            if id(item) in visited:
                continue
            visited.add(id(item))
            stack.append(iter(item.to_numpy(dtype=object, copy=True).flat))
        elif hasattr(item, "__array__") and not isinstance(item, np.generic):
            raise ValidationError(
                f"{name} has an unsupported opaque array-like label source"
            )
        elif isinstance(item, Sequence) and not isinstance(
            item, (str, bytes, bytearray)
        ):
            if id(item) in visited:
                continue
            visited.add(id(item))
            stack.append(iter(item))


def axis_keys(axis: pd.Index[Any], *, name: str) -> tuple[tuple[type, object], ...]:
    if isinstance(axis, pd.MultiIndex):
        raise ValidationError(f"{name} labels must be unique and one-dimensional")
    try:
        unique = axis.is_unique
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{name} labels must be nonmissing scalars") from error
    if not unique:
        raise ValidationError(f"{name} labels must be unique and one-dimensional")
    result: list[tuple[type, object]] = []
    for label in axis.tolist():
        try:
            missing = pd.isna(label)
            if not isinstance(missing, bool) or missing:
                raise ValidationError(f"{name} labels must be nonmissing scalars")
            hash(label)
        except (TypeError, ValueError) as error:
            if isinstance(error, ValidationError):
                raise
            raise ValidationError(
                f"{name} labels must be nonmissing scalars"
            ) from error
        result.append((type(label), label))
    return tuple(result)


def align_taxon_parameter(value: object, *, name: str, taxa: tuple[str, ...]) -> object:
    """Align labeled vectors and covariance axes to explicit taxon identities."""
    if isinstance(value, pd.Series):
        if type(value) is not pd.Series or name not in {"ppe", "fall_speed_m_s"}:
            raise ValidationError(f"{name} has unsupported labeled structure")
        source = value.copy(deep=True)
        keys = axis_keys(source.index, name=f"{name} taxon")
        expected = tuple((type(taxon), taxon) for taxon in taxa)
        if set(keys) != set(expected):
            raise ValidationError(f"{name} labels differ from taxon_ids")
        positions = {key: index for index, key in enumerate(keys)}
        return source.iloc[[positions[key] for key in expected]].copy(deep=True)
    if isinstance(value, pd.DataFrame):
        if type(value) is not pd.DataFrame or name != "ppe_covariance":
            raise ValidationError(f"{name} has unsupported labeled structure")
        frame = value.copy(deep=True)
        rows = axis_keys(frame.index, name=f"{name} row taxon")
        columns = axis_keys(frame.columns, name=f"{name} column taxon")
        expected = tuple((type(taxon), taxon) for taxon in taxa)
        if set(rows) != set(expected) or set(columns) != set(expected):
            raise ValidationError(f"{name} labels differ from taxon_ids")
        row_positions = {key: index for index, key in enumerate(rows)}
        column_positions = {key: index for index, key in enumerate(columns)}
        return frame.iloc[
            [row_positions[key] for key in expected],
            [column_positions[key] for key in expected],
        ].copy(deep=True)
    return value


def align_site_bin_matrix(
    value: object, *, name: str, sites: tuple[str, ...], bins: tuple[str, ...]
) -> object:
    """Align a labeled matrix to its explicit site and time-bin rosters."""
    if isinstance(value, pd.DataFrame):
        if type(value) is not pd.DataFrame:
            raise ValidationError(f"{name} has unsupported labeled structure")
        frame = value.copy(deep=True)
        rows = axis_keys(frame.index, name=f"{name} site")
        columns = axis_keys(frame.columns, name=f"{name} bin")
        expected_rows = tuple((type(site), site) for site in sites)
        expected_columns = tuple((type(bin_id), bin_id) for bin_id in bins)
        if set(rows) != set(expected_rows) or set(columns) != set(expected_columns):
            raise ValidationError(f"{name} labels differ from site_ids or bin_ids")
        row_positions = {key: index for index, key in enumerate(rows)}
        column_positions = {key: index for index, key in enumerate(columns)}
        return frame.iloc[
            [row_positions[key] for key in expected_rows],
            [column_positions[key] for key in expected_columns],
        ].copy(deep=True)
    if isinstance(value, (pd.Series, pd.Index)):
        raise ValidationError(f"{name} has unsupported labeled structure")
    return value
