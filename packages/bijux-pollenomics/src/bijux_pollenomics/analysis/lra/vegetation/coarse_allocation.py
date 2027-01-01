"""Exact conditional group-cover bounds under fine-taxon response uncertainty."""

from fractions import Fraction


def group_cover_bounds(
    group_mass: Fraction,
    other_mass: Fraction,
    response_first: Fraction,
    response_second: Fraction,
    response_other: Fraction,
    *,
    fine_taxa: tuple[str, str],
    other_taxa: tuple[str, ...],
) -> tuple[Fraction, Fraction]:
    """Bound inverse-response group cover over one common fine allocation."""
    vals = (group_mass, other_mass, response_first, response_second, response_other)
    if (
        any(type(v) is not Fraction for v in vals)
        or group_mass < 0
        or other_mass < 0
        or group_mass + other_mass != 1
        or min(response_first, response_second, response_other) <= 0
        or len(fine_taxa) != 2
        or not other_taxa
        or any(
            not isinstance(x, str) or not x.strip() or x != x.strip()
            for x in (*fine_taxa, *other_taxa)
        )
        or len(set((*fine_taxa, *other_taxa))) != len(fine_taxa) + len(other_taxa)
    ):
        raise ValueError(
            "closed disjoint taxa and positive exact response are required"
        )
    other = other_mass / response_other

    def cover(first_pollen: Fraction) -> Fraction:
        corrected = (
            first_pollen / response_first
            + (group_mass - first_pollen) / response_second
        )
        return corrected / (corrected + other)

    endpoint_a, endpoint_b = cover(Fraction()), cover(group_mass)
    return min(endpoint_a, endpoint_b), max(endpoint_a, endpoint_b)
