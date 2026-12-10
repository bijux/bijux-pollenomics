"""Snapshot supported scalar array containers before numeric conversion."""

from __future__ import annotations

from typing import Any, cast

import numpy as np

from bijux_pollenomics_lra.models.errors import ValidationError


def _snapshot_scalar_arrays(values: list[object], name: str) -> list[object]:
    """Detach recognized unmasked scalar arrays; opaque values remain borrowed."""
    result: list[object] = []
    for value in values:
        seen: set[int] = set()
        while (
            type(value) in (np.ndarray, np.ma.MaskedArray)
            and cast(Any, value).ndim == 0
        ):
            if type(value) is np.ma.MaskedArray and np.ma.is_masked(value):
                raise ValidationError(
                    f"{name} contains masked, unresolved missing values"
                )
            if len(seen) >= 32 or id(value) in seen:
                raise ValidationError(f"{name} has recursive scalar containers")
            seen.add(id(value))
            value = cast(Any, value).item()
        result.append(value)
    return result
