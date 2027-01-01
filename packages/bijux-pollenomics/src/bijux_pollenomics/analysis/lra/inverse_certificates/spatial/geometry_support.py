"""Time-support checks for finite source-owned basin geometry scenarios."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True)
class Geometry:
    """A source-owned geometry on a half-open interval in a shared time axis."""

    basin: str
    source: str
    geometry: str
    start: Fraction
    end: Fraction
    radius_m: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                not isinstance(x, str) or not x or x != x.strip()
                for x in (self.basin, self.source, self.geometry)
            )
            or any(
                not isinstance(x, Fraction)
                for x in (self.start, self.end, self.radius_m)
            )
            or self.start >= self.end
            or self.radius_m <= 0
        ):
            raise ValueError(
                "canonical identities, ordered interval and positive radius required"
            )


@dataclass(frozen=True)
class Selection:
    """A support status and intersecting source/geometry witnesses."""

    status: Literal["unique", "ambiguous", "missing"]
    witnesses: tuple[tuple[str, str, Fraction, Fraction, Fraction], ...]


def select_geometry(
    rows: tuple[Geometry, ...], basin: str, start: Fraction, end: Fraction
) -> Selection:
    """Check complete single-geometry support without transferring between basins."""
    if (
        not isinstance(basin, str)
        or not basin
        or basin != basin.strip()
        or not isinstance(start, Fraction)
        or not isinstance(end, Fraction)
        or start >= end
        or any(not isinstance(row, Geometry) for row in rows)
    ):
        raise ValueError("a named basin and ordered exact sample interval are required")
    relevant = tuple(
        r for r in rows if r.basin == basin and r.start < end and r.end > start
    )
    witnesses = tuple(
        sorted({(r.source, r.geometry, r.radius_m, r.start, r.end) for r in relevant})
    )
    boundaries = sorted(
        {
            start,
            end,
            *(max(start, r.start) for r in relevant),
            *(min(end, r.end) for r in relevant),
        }
    )
    active_sets = []
    for left, right in zip(boundaries, boundaries[1:], strict=False):
        midpoint = (left + right) / 2
        active_sets.append(
            {(r.geometry, r.radius_m) for r in relevant if r.start <= midpoint < r.end}
        )
    if any(not active for active in active_sets):
        return Selection("missing", witnesses)
    if (
        any(len(active) != 1 for active in active_sets)
        or len(set.union(*active_sets)) != 1
    ):
        return Selection("ambiguous", witnesses)
    return Selection("unique", witnesses)
