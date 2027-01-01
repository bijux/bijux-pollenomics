"""Exact two-cell coordinate-area and error-budget controls."""

from fractions import Fraction


def area_means(cover: tuple[Fraction, Fraction]) -> tuple[Fraction, Fraction]:
    """Return physical and naïve projected cover for x→x² on [1,3]×[0,1]."""
    if len(cover) != 2 or any(
        not isinstance(x, Fraction) or not 0 <= x <= 1 for x in cover
    ):
        raise ValueError("two exact cover fractions in [0, 1] are required")
    # Physical cell areas are (1,1); coordinate-projected areas are (3,5).
    return (cover[0] + cover[1]) / 2, (3 * cover[0] + 5 * cover[1]) / 8


def error_bound(
    total_area: Fraction, jacobian: Fraction, resampling: Fraction, boundary: Fraction
) -> Fraction:
    """Bound mean error by declared absolute covered-area error budgets."""
    values = (total_area, jacobian, resampling, boundary)
    if (
        any(not isinstance(x, Fraction) for x in values)
        or total_area <= 0
        or any(x < 0 for x in values[1:])
    ):
        raise ValueError("positive exact total and nonnegative error budgets required")
    return (jacobian + resampling + boundary) / total_area


def support_svg() -> str:
    """Show equal physical cells and their unequal projected coordinate widths."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 130" role="img" '
        'aria-label="Two physical cells and their non-equal projected areas">'
        '<text x="10" y="20">Physical: each area 1</text>'
        '<rect x="10" y="30" width="100" height="30" fill="#245f99"/><rect x="110" y="30" width="100" height="30" fill="#ddd"/>'
        '<text x="10" y="85">Projected: coordinate areas 3 and 5</text>'
        '<rect x="10" y="95" width="75" height="30" fill="#245f99"/><rect x="85" y="95" width="125" height="30" fill="#ddd"/></svg>'
    )
