"""Finite point-observation cover envelopes under a singular anisotropic metric."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True)
class Cell:
    """A finite target cell with coordinates and normalized physical-area weight."""

    identity: str
    x: Fraction
    y: Fraction
    weight: Fraction


@dataclass(frozen=True)
class Measurement:
    """A source-owned point-value interval on one declared finite cell."""

    cell: str
    source: str
    low: Fraction
    high: Fraction


@dataclass(frozen=True)
class Envelope:
    """Globally attainable lower and upper fields and their weighted means."""

    rows: tuple[tuple[str, Fraction, Fraction, Literal["observed", "model_bound"]], ...]
    lower_mean: Fraction
    upper_mean: Fraction


def envelopes(
    cells: tuple[Cell, ...],
    measurements: tuple[Measurement, ...],
    scale: Fraction | None,
) -> Envelope | None:
    """Evaluate exact finite envelopes under d(p,q)=scale*|p.x-q.x|.

    This pseudometric is the norm induced by diag(scale²,0), so y displacement
    is unconstrained only in coordinate space: the modeled field must be equal
    at zero metric distance. Missing regularity or all observations returns
    unavailable; incompatible intervals raise rather than becoming zeros.
    """
    if (
        not isinstance(cells, tuple)
        or not cells
        or any(not isinstance(c, Cell) for c in cells)
        or any(
            type(c.identity) is not str
            or not c.identity
            or c.identity != c.identity.strip()
            for c in cells
        )
        or len({c.identity for c in cells}) != len(cells)
        or any(
            type(value) is not Fraction for c in cells for value in (c.x, c.y, c.weight)
        )
        or any(c.weight < 0 for c in cells)
        or sum((c.weight for c in cells), Fraction()) != 1
    ):
        raise ValueError(
            "a nonempty unique cell frame with normalized nonnegative weights is required"
        )
    by_id = {c.identity: c for c in cells}
    if not isinstance(measurements, tuple) or any(
        not isinstance(m, Measurement)
        or type(m.source) is not str
        or not m.source
        or m.source != m.source.strip()
        or type(m.cell) is not str
        or not m.cell
        or m.cell != m.cell.strip()
        or m.cell not in by_id
        or type(m.low) is not Fraction
        or type(m.high) is not Fraction
        or not 0 <= m.low <= m.high <= 1
        for m in measurements
    ):
        raise ValueError("source-owned intervals on declared cells are required")
    if scale is None:
        return None
    if type(scale) is not Fraction or scale < 0:
        raise ValueError("a nonnegative exact gradient scale is required")
    if not measurements:
        return None
    for first in measurements:
        for second in measurements:
            separation = scale * abs(by_id[first.cell].x - by_id[second.cell].x)
            if first.low - second.high > separation:
                raise ValueError(
                    "measurement intervals conflict under the declared metric"
                )
    rows: list[tuple[str, Fraction, Fraction, Literal["observed", "model_bound"]]] = []
    for cell in cells:
        lower = max(
            Fraction(),
            *(m.low - scale * abs(cell.x - by_id[m.cell].x) for m in measurements),
        )
        upper = min(
            Fraction(1),
            *(m.high + scale * abs(cell.x - by_id[m.cell].x) for m in measurements),
        )
        observed = any(m.cell == cell.identity for m in measurements)
        rows.append(
            (cell.identity, lower, upper, "observed" if observed else "model_bound")
        )
    lower_mean = sum(
        (cell.weight * row[1] for cell, row in zip(cells, rows, strict=True)),
        Fraction(),
    )
    upper_mean = sum(
        (cell.weight * row[2] for cell, row in zip(cells, rows, strict=True)),
        Fraction(),
    )
    return Envelope(tuple(rows), lower_mean, upper_mean)
