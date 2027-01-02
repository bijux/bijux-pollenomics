"""Exact finite-cell controls for conditional deposition discrepancy bounds."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Cell:
    """A shared cell with exact area, source density and two receiver responses."""

    name: str
    area: Fraction
    vegetation: Fraction
    at_u: Fraction
    at_v: Fraction
    lipschitz: Fraction | None
    in_a: bool
    in_b: bool


@dataclass(frozen=True, slots=True)
class Bound:
    """Exact discrepancy and conditional geometry and receiver bounds."""

    discrepancy: Fraction
    geometry: Fraction
    receiver: Fraction | None
    combined: Fraction | None


def assess(
    cells: tuple[Cell, ...],
    distance: Fraction,
    *,
    crs_a: str,
    crs_b: str,
    area_unit_a: str,
    area_unit_b: str,
    distance_unit: str,
) -> Bound:
    """Bound B-at-v against A-at-u through B-at-u, or withhold a bound.

    The finite data must be accompanied by a separately established bound on
    receiver variation over the complete positional uncertainty interval.
    """
    if (
        type(cells) is not tuple
        or not cells
        or type(distance) is not Fraction
        or distance < 0
        or crs_a != "synthetic-cartesian"
        or crs_b != crs_a
        or distance_unit != "unit"
        or area_unit_a != "unit²"
        or area_unit_b != area_unit_a
        or any(type(cell) is not Cell for cell in cells)
    ):
        raise ValueError(
            "aligned cells, coordinate systems, units and distance required"
        )
    names = [cell.name for cell in cells]
    if any(not name for name in names) or len(names) != len(set(names)):
        raise ValueError("cell identities must be nonempty and unique")
    for cell in cells:
        values = (cell.area, cell.vegetation, cell.at_u, cell.at_v)
        if (
            any(type(value) is not Fraction for value in values)
            or cell.area <= 0
            or not 0 <= cell.vegetation <= 1
            or cell.at_u < 0
            or cell.at_v < 0
            or type(cell.in_a) is not bool
            or type(cell.in_b) is not bool
            or (
                cell.lipschitz is not None
                and (type(cell.lipschitz) is not Fraction or cell.lipschitz < 0)
            )
        ):
            raise ValueError("invalid cell measure, source, response or ownership")
        if (
            cell.lipschitz is not None
            and abs(cell.at_u - cell.at_v) > cell.lipschitz * distance
        ):
            raise ValueError("receiver responses contradict the declared bound")
    deposited_a = sum(
        (c.area * c.vegetation * c.at_u for c in cells if c.in_a), Fraction()
    )
    deposited_b = sum(
        (c.area * c.vegetation * c.at_v for c in cells if c.in_b), Fraction()
    )
    k = max(
        (c.vegetation * c.at_u for c in cells if c.in_a or c.in_b), default=Fraction()
    )
    delta_area = sum((c.area for c in cells if c.in_a != c.in_b), Fraction())
    receiver = (
        None
        if any(c.lipschitz is None for c in cells if c.in_b)
        else distance
        * sum(
            (
                c.area * c.vegetation * c.lipschitz
                for c in cells
                if c.in_b and c.lipschitz is not None
            ),
            Fraction(),
        )
    )
    geometry = k * delta_area
    return Bound(
        abs(deposited_b - deposited_a),
        geometry,
        receiver,
        None if receiver is None else geometry + receiver,
    )
