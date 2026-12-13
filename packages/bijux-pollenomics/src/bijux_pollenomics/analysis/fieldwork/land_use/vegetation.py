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
LAND_COVER_RULE = (
    "Legacy forest_cover is published ET plus ST, a source tree and "
    "tall-shrub proxy. source_tree_shrub_cover retains its unrounded "
    "sum. tree_assigned_cover sums the declared 3 conifer and 11 "
    "broadleaved taxa; this operational grouping is not a source "
    "botanical classification. Neither proxy measures local forest. "
    "OL is open, GL is grassland, and AL is agricultural percentage cover. "
    "Source no-pollen and zero-taxon-mass rows retain their windows and "
    "quality, while their modeled cover values are unavailable."
)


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


def vegetation_proxy_fields(
    reconstruction: object, *, available: bool
) -> dict[str, object]:
    """Export both proxies and their operational group membership."""
    source, assigned = vegetation_proxy_values(reconstruction, available=available)
    return {
        "source_tree_shrub_cover": source,
        "tree_assigned_cover": assigned,
        "tree_assigned_conifers": "; ".join(CONIFER_TAXA),
        "tree_assigned_broadleaved_trees": "; ".join(BROADLEAVED_TREE_TAXA),
    }
