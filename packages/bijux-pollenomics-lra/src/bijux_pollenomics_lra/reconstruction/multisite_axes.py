"""Bind named multisite matrices before numerical conversion."""

from __future__ import annotations

from typing import cast

import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.labeled_axes import axis_keys, reject_embedded_labels


def align_multisite_inputs(
    counts: object, responses: object, taxon_measured: object
) -> tuple[object, object, object]:
    """Use count labels as the canonical roster; refuse unbound mixed inputs.

    Three unlabeled objects retain their positional semantics. When any input
    is a DataFrame, all three must be ordinary DataFrames with unique and
    matching site and taxon labels. Alignment is performed on owned snapshots.
    """
    inputs = (counts, responses, taxon_measured)
    for name, value in zip(
        ("counts", "responses", "taxon_measured"), inputs, strict=True
    ):
        reject_embedded_labels(value, name=name, allowed_root=(pd.DataFrame,))
    if not any(isinstance(value, pd.DataFrame) for value in inputs):
        return inputs
    if any(type(value) is not pd.DataFrame for value in inputs):
        raise ValidationError(
            "Named multisite inputs require three ordinary DataFrames"
        )
    frames = tuple(cast(pd.DataFrame, value).copy(deep=True) for value in inputs)
    site_keys = axis_keys(frames[0].index, name="site")
    taxon_keys = axis_keys(frames[0].columns, name="taxon")
    aligned = [frames[0]]
    for name, frame in zip(("responses", "taxon_measured"), frames[1:], strict=True):
        sites = axis_keys(frame.index, name=f"{name} site")
        taxa = axis_keys(frame.columns, name=f"{name} taxon")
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
