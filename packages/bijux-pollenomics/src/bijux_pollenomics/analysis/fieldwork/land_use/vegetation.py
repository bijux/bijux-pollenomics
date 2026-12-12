"""Declared operational tree groups for source-bound vegetation comparisons."""

from __future__ import annotations

from collections.abc import Mapping
from math import fsum, isfinite

CONIFER_TAXA = ("Abies.alba", "Picea", "Pinus")
BROADLEAVED_TREE_TAXA = (
    "Alnus.glutinosa",
    "Betula",
    "Carpinus.betulus",
    "Carpinus.orientalis",
    "Castanea",
    "Fagus.sylvatica",
    "Fraxinus",
    "Quercus.deciduous",
    "Quercus.evergreen",
    "Tilia",
    "Ulmus",
)
TREE_ASSIGNED_TAXA = CONIFER_TAXA + BROADLEAVED_TREE_TAXA


def vegetation_proxy_values(
    reconstruction: object, *, available: bool
) -> tuple[float | None, float | None]:
    """Return source ET+ST and operational 14-taxon sums without display rounding.

    The grouping is a declared convention, not a source botanical classification
    or a measurement of local forest. Unavailable rows never supply numeric sums.
    """
    if not available:
        return None, None
    if not isinstance(reconstruction, Mapping):
        raise ValueError("LandClim modeled values must be a mapping")
    values: dict[str, float] = {}
    for key in ("ET", "ST", *TREE_ASSIGNED_TAXA):
        value = reconstruction.get(key)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(value)
            or value < 0
        ):
            raise ValueError(f"LandClim {key} must be a finite nonnegative number")
        values[key] = float(value)
    return (
        fsum((values["ET"], values["ST"])),
        fsum(
            (
                fsum(values[taxon] for taxon in CONIFER_TAXA),
                fsum(values[taxon] for taxon in BROADLEAVED_TREE_TAXA),
            )
        ),
    )
