"""Bind supplied shared local realizations before numeric conversion."""

from __future__ import annotations

import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.labeled_axes import axis_keys


def align_shared_local_draws(counts: object, ppe: object) -> tuple[object, object]:
    """Use count repeat order for two labelled draws; arrays remain positional.

    This binds only the two local inputs. It does not authenticate a pairing
    with regional draws or assign repeat identities to generated realizations.
    """
    labeled = tuple(
        isinstance(value, (pd.Series, pd.DataFrame)) for value in (counts, ppe)
    )
    if not any(labeled):
        return counts, ppe
    if type(counts) is not pd.DataFrame or type(ppe) is not pd.DataFrame:
        raise ValidationError(
            "Labeled local repeats require both count and PPE DataFrames"
        )
    # Capture both frames before looking at their labels and values.
    count_frame = counts.copy(deep=True)
    ppe_frame = ppe.copy(deep=True)
    try:
        count_keys = axis_keys(count_frame.index, name="local count repeat")
        ppe_keys = axis_keys(ppe_frame.index, name="local PPE repeat")
    except (TypeError, ValueError) as error:
        if isinstance(error, ValidationError):
            raise
        raise ValidationError(
            "Local repeat labels must be unique nonmissing scalars"
        ) from error
    if set(count_keys) != set(ppe_keys):
        raise ValidationError("Local count and PPE repeat labels differ")
    ppe_positions = {key: index for index, key in enumerate(ppe_keys)}
    return count_frame, ppe_frame.iloc[[ppe_positions[key] for key in count_keys]].copy(
        deep=True
    )
