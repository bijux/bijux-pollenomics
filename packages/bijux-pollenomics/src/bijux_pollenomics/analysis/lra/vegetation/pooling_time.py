"""Exact synthetic count-pooling versus subwindow inversion."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Window:
    """A supported time window with two taxon counts and fixed identity."""

    site: str
    axis: tuple[str, str]
    background: str
    start: int
    end: int
    forest_count: int
    other_count: int
    chronology_supported: bool


def inverse(forest: int, other: int, productivity: Fraction) -> Fraction:
    """Invert a binary normalized diagonal response with a fixed PPE ratio."""
    if (
        type(forest) is not int
        or type(other) is not int
        or forest < 0
        or other < 0
        or forest + other == 0
        or type(productivity) is not Fraction
        or productivity <= 0
    ):
        raise ValueError(
            "nonnegative counts, positive total and productivity are required"
        )
    return Fraction(forest, 1) / (forest + productivity * other)


def compare(
    first: Window, second: Window, productivity: Fraction
) -> tuple[Fraction, Fraction]:
    """Return pooled-count inversion and count-weighted subwindow inversions."""
    if (
        not isinstance(first.site, str)
        or not first.site.strip()
        or first.site != first.site.strip()
        or not isinstance(first.background, str)
        or not first.background.strip()
        or first.background != first.background.strip()
        or not isinstance(first.axis, tuple)
        or len(first.axis) != 2
        or any(
            not isinstance(t, str) or not t.strip() or t != t.strip()
            for t in first.axis
        )
        or first.axis[0] == first.axis[1]
        or (first.site, first.axis, first.background)
        != (second.site, second.axis, second.background)
        or type(first.chronology_supported) is not bool
        or not first.chronology_supported
        or type(second.chronology_supported) is not bool
        or not second.chronology_supported
        or type(first.start) is not int
        or type(first.end) is not int
        or type(second.start) is not int
        or type(second.end) is not int
        or not first.start < first.end <= second.start < second.end
    ):
        raise ValueError(
            "matching identities and ordered supported windows are required"
        )
    v1 = inverse(first.forest_count, first.other_count, productivity)
    v2 = inverse(second.forest_count, second.other_count, productivity)
    n1 = first.forest_count + first.other_count
    n2 = second.forest_count + second.other_count
    pooled = inverse(
        first.forest_count + second.forest_count,
        first.other_count + second.other_count,
        productivity,
    )
    return pooled, (n1 * v1 + n2 * v2) / (n1 + n2)
