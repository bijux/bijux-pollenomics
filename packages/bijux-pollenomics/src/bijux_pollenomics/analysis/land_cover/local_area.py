"""Sharp local-cover bounds under a qualified nested area mean."""

from fractions import Fraction


def local_bounds(
    total_area: Fraction,
    local_area: Fraction,
    regional_mean: Fraction,
    *,
    total_unit: str,
    local_unit: str,
) -> tuple[Fraction, Fraction, Fraction | None, Fraction | None]:
    """Return local extrema and corresponding outside-cover witnesses."""
    if (
        any(type(x) is not Fraction for x in (total_area, local_area, regional_mean))
        or not 0 < local_area <= total_area
        or not 0 <= regional_mean <= 1
        or not isinstance(total_unit, str)
        or not total_unit.strip()
        or total_unit != total_unit.strip()
        or total_unit != local_unit
    ):
        raise ValueError(
            "positive nested areas in one declared unit and unit mean required"
        )
    covered = total_area * regional_mean
    outside = total_area - local_area
    lower = max(Fraction(), (covered - outside) / local_area)
    upper = min(Fraction(1), covered / local_area)
    if not outside:
        return lower, upper, None, None
    return (
        lower,
        upper,
        (covered - local_area * lower) / outside,
        (covered - local_area * upper) / outside,
    )
