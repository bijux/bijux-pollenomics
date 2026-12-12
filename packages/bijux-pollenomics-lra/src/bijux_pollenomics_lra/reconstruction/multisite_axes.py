"""Bind named multisite matrices before numerical conversion."""

from __future__ import annotations

from typing import Any, cast

import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError


def _axis_keys(axis: pd.Index[Any], *, name: str) -> tuple[tuple[type, object], ...]:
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


def align_multisite_inputs(
    counts: object, responses: object, taxon_measured: object
) -> tuple[object, object, object]:
    """Use count labels as the canonical roster; refuse unbound mixed inputs.

    Three unlabeled objects retain their positional semantics. When any input
    is a DataFrame, all three must be ordinary DataFrames with unique and
    matching site and taxon labels. Alignment is performed on owned snapshots.
    """
    inputs = (counts, responses, taxon_measured)
    if not any(isinstance(value, pd.DataFrame) for value in inputs):
        return inputs
    if any(type(value) is not pd.DataFrame for value in inputs):
        raise ValidationError(
            "Named multisite inputs require three ordinary DataFrames"
        )
    frames = tuple(cast(pd.DataFrame, value).copy(deep=True) for value in inputs)
    site_keys = _axis_keys(frames[0].index, name="site")
    taxon_keys = _axis_keys(frames[0].columns, name="taxon")
    aligned = [frames[0]]
    for name, frame in zip(("responses", "taxon_measured"), frames[1:], strict=True):
        sites = _axis_keys(frame.index, name=f"{name} site")
        taxa = _axis_keys(frame.columns, name=f"{name} taxon")
        if set(sites) != set(site_keys) or set(taxa) != set(taxon_keys):
            raise ValidationError(f"{name} labels differ from the counts roster")
        site_positions = {key: index for index, key in enumerate(sites)}
        taxon_positions = {key: index for index, key in enumerate(taxa)}
        aligned.append(
            frame.iloc[
                [site_positions[key] for key in site_keys],
                [taxon_positions[key] for key in taxon_keys],
            ].copy(deep=True)
        )
    return aligned[0], aligned[1], aligned[2]
