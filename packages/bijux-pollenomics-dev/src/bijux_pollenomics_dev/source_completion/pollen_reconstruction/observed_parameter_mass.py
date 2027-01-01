"""Count support for a parameter panel on the literal reported pollen axis."""

from __future__ import annotations

from collections.abc import Collection, Mapping


def partition_reported_counts(
    counts: Mapping[str, int], panel_names: Collection[str], reported_nisp: int
) -> tuple[int, int]:
    """Return included and excluded NISP after validating the reported denominator."""
    if type(reported_nisp) is not int or reported_nisp < 0:
        raise ValueError("Reported source NISP sum must be a nonnegative integer")
    if isinstance(panel_names, (str, bytes)) or not isinstance(panel_names, Collection):
        raise TypeError("Parameter panel must be a collection of taxon names")
    if any(not isinstance(name, str) or not name.strip() for name in panel_names):
        raise ValueError("Parameter panel taxon names must be nonempty text")
    included = 0
    excluded = 0
    for name, count in counts.items():
        if type(count) is not int or count < 0:
            raise ValueError("source NISP count must be a nonnegative integer")
        if name in panel_names:
            included += count
        else:
            excluded += count
    if included + excluded != reported_nisp:
        raise ValueError(
            "mapped plus residual mass does not conserve reported source NISP"
        )
    return included, excluded
