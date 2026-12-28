"""Spherical area and weighted support enclosures for Swedish LandClim cells."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from .classification import classify_means
from .inputs import WINDOWS, CellWindow
from .spherical_cells import Enclosure, relative_area, square_kilometre_factor

_ZERO = Fraction()
_HALF = Fraction(1, 2)


def _sum_weights(counts: Counter[Fraction]) -> Enclosure:
    totals = [
        sum(
            (
                count * getattr(relative_area(lat), endpoint)
                for lat, count in counts.items()
            ),
            _ZERO,
        )
        for endpoint in ("lower", "upper")
    ]
    return Enclosure(*totals)


def _ratio(numerator: Enclosure, denominator: Enclosure) -> Enclosure:
    if denominator.lower <= 0:
        raise ValueError("Spherical mean needs positive total support")
    corners = [
        n / d
        for n in (numerator.lower, numerator.upper)
        for d in (denominator.lower, denominator.upper)
    ]
    return Enclosure(min(corners), max(corners))


@dataclass(frozen=True)
class _WeightedMean:
    latitude_counts: Counter[Fraction]
    latitude_values: dict[Fraction, Fraction]

    def values(self) -> Enclosure:
        ratios = {
            value / self.latitude_counts[lat]
            for lat, value in self.latitude_values.items()
        }
        if len(ratios) == 1:
            (value,) = ratios
            return Enclosure(value, value)
        lower = upper = _ZERO
        for latitude, coefficient in self.latitude_values.items():
            weight = relative_area(latitude)
            endpoints = (coefficient * weight.lower, coefficient * weight.upper)
            lower += min(endpoints)
            upper += max(endpoints)
        return _ratio(Enclosure(lower, upper), _sum_weights(self.latitude_counts))

    def contrast(self, earlier: _WeightedMean) -> Enclosure:
        if self.latitude_counts == earlier.latitude_counts:
            # Refer both numerators to one denominator so exact cancellations
            # do not become spurious intervals about zero.
            coefficients = {
                lat: value - earlier.latitude_values[lat]
                for lat, value in self.latitude_values.items()
            }
            return _WeightedMean(self.latitude_counts, coefficients).values()
        return self.values().difference(earlier.values())


@dataclass(frozen=True)
class Population:
    """Keyed full-cell support and finite modeled cover on one source window."""

    cells: tuple[CellWindow, ...]
    coordinates: dict[str, Fraction]
    metric_values: dict[str, dict[str, Fraction]]

    @classmethod
    def from_cells(cls, cells: Iterable[CellWindow]) -> Population:
        """Capture each declared eligible cell once on its source window."""
        selected = tuple(cells)
        coordinates = {cell.grid_id: Fraction(cell.latitude) for cell in selected}
        if len(coordinates) != len(selected) or any(
            cell.status != "eligible" for cell in selected
        ):
            raise ValueError(
                "A spherical support population requires unique eligible cells"
            )
        return cls(
            selected,
            coordinates,
            {
                cell.grid_id: {
                    key: Fraction(value)
                    for key, value in classify_means(cell.estimates).items()
                    if key != "cereal_share_non_tree" and value is not None
                }
                for cell in selected
            },
        )

    def mean(self, metric: str) -> _WeightedMean | None:
        """Form exact numerator coefficients grouped by shared latitude."""
        if not self.cells:
            return None
        totals: dict[Fraction, Fraction] = {}
        for grid, latitude in self.coordinates.items():
            totals[latitude] = (
                totals.get(latitude, _ZERO) + self.metric_values[grid][metric]
            )
        return _WeightedMean(Counter(self.coordinates.values()), totals)

    def geometry(self) -> dict[str, Any]:
        """Enclose absolute and normalized modeled area for the same keyed support."""
        counts = Counter(self.coordinates.values())
        dimensionless = _sum_weights(counts)
        factor = square_kilometre_factor()

        def normalized(latitude: Fraction) -> tuple[str, str]:
            if len(counts) == 1:
                exact = Fraction(1, counts[latitude])
                return str(exact), str(exact)
            enclosure = _ratio(relative_area(latitude), dimensionless)
            return Enclosure(
                enclosure.lower, min(enclosure.upper, Fraction(1))
            ).as_strings()

        return {
            "area_km2": Enclosure(
                dimensionless.lower * factor.lower, dimensionless.upper * factor.upper
            ).as_strings(),
            "normalized_weights": {
                grid: normalized(lat) for grid, lat in sorted(self.coordinates.items())
            },
        }


def compare(
    old: Population,
    shared_old: Population,
    shared_new: Population,
    new: Population,
    metric: str,
) -> tuple[dict[str, Enclosure | None], str]:
    """Enclose the three support terms, preserving unavailable intersections."""
    a, x, y, b = (item.mean(metric) for item in (old, shared_old, shared_new, new))

    def difference(
        after: _WeightedMean | None, before: _WeightedMean | None
    ) -> Enclosure | None:
        return (
            after.contrast(before) if after is not None and before is not None else None
        )

    net, matched = difference(b, a), difference(y, x)
    if net is None or matched is None:
        verdict = "unavailable"
    elif (matched.lower > 0 > net.upper) or (net.lower > 0 > matched.upper):
        verdict = "strict_reversal"
    elif (matched.upper <= 0 or net.lower >= 0) and (
        matched.lower >= 0 or net.upper <= 0
    ):
        verdict = "no_strict_reversal"
    else:
        verdict = "unresolved"
    return {
        "older_mean": a.values() if a is not None else None,
        "older_intersection_mean": x.values() if x is not None else None,
        "younger_intersection_mean": y.values() if y is not None else None,
        "younger_mean": b.values() if b is not None else None,
        "difference_pp": net,
        "older_support_pp": difference(x, a),
        "within_cell_pp": matched,
        "newer_support_pp": difference(b, y),
    }, verdict


def latitude_regimes(cells: tuple[CellWindow, ...]) -> list[dict[str, Any]]:
    """Partition the closed ±0.5° shift domain by exact roster breakpoints."""
    recent = set(WINDOWS[:8])
    eligible: dict[str, set[tuple[int, int]]] = {}
    coordinates = {}
    for cell in cells:
        coordinates[cell.grid_id] = Fraction(cell.latitude)
        if cell.status == "eligible":
            eligible.setdefault(cell.grid_id, set()).add(
                (cell.younger_bp, cell.older_bp)
            )
    fixed = {
        grid: coordinates[grid]
        for grid, windows in eligible.items()
        if recent <= windows
    }
    south, north = 58, 61
    breaks = sorted(
        {
            -_HALF,
            _HALF,
            *(
                lat - edge
                for lat in fixed.values()
                for edge in (south, north)
                if -_HALF <= lat - edge <= _HALF
            ),
        }
    )

    def roster(shift: Fraction) -> list[str]:
        return sorted(
            grid for grid, lat in fixed.items() if south + shift <= lat < north + shift
        )

    intervals = [
        {
            "lower": str(lo),
            "upper": str(hi),
            "both_endpoints_included": False,
            "grid_ids": roster((lo + hi) / 2),
        }
        for lo, hi in zip(breaks[:-1], breaks[1:], strict=True)
    ]
    points = [
        {
            "lower": str(k),
            "upper": str(k),
            "both_endpoints_included": True,
            "grid_ids": roster(k),
        }
        for k in breaks
    ]
    return sorted(
        points + intervals,
        key=lambda record: (Fraction(record["lower"]), Fraction(record["upper"])),
    )
