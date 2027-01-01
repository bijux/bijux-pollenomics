"""Conditional marker-based concentration on a native sample aliquot."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class MarkerAliquot:
    """Native count and spike values for one declared physical aliquot."""

    sample_id: str
    taxon_id: str
    pollen_count: int
    marker_count: int
    added_markers: Fraction
    volume_cm3: Fraction


def grains_per_cm3(aliquot: MarkerAliquot) -> Fraction:
    """Calculate concentration under equal marker/pollen recovery assumptions.

    The spike must refer to the same processed volume and counted aliquot as
    the pollen and marker counts. This function does not establish that premise.
    """
    if not isinstance(aliquot, MarkerAliquot):
        raise ValueError("a native marker aliquot is required")
    if (
        any(
            type(v) is not str or not v or v != v.strip()
            for v in (aliquot.sample_id, aliquot.taxon_id)
        )
        or type(aliquot.pollen_count) is not int
        or aliquot.pollen_count < 0
        or type(aliquot.marker_count) is not int
        or aliquot.marker_count <= 0
        or type(aliquot.added_markers) is not Fraction
        or aliquot.added_markers <= 0
        or type(aliquot.volume_cm3) is not Fraction
        or aliquot.volume_cm3 <= 0
    ):
        raise ValueError(
            "canonical owners, nonnegative pollen and positive marker inputs required"
        )
    return (
        Fraction(aliquot.pollen_count, aliquot.marker_count)
        * aliquot.added_markers
        / aliquot.volume_cm3
    )
