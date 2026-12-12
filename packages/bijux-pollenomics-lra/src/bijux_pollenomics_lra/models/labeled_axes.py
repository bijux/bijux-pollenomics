"""Validate and align explicit labeled scientific input axes."""

from __future__ import annotations

from typing import Any

import pandas as pd

from .errors import ValidationError


def axis_keys(axis: pd.Index[Any], *, name: str) -> tuple[tuple[type, object], ...]:
    if isinstance(axis, pd.MultiIndex) or not axis.is_unique:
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
