"""Exact paired cereal and other-open changes on a fixed area denominator."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Cell:
    """One cell's cereal and other-open fractions in two periods."""

    cereal_before: Fraction
    other_before: Fraction
    cereal_after: Fraction
    other_after: Fraction


def changes(
    weights: tuple[Fraction, ...], scenarios: tuple[tuple[Cell, ...], ...]
) -> tuple[tuple[Fraction, Fraction, Fraction], ...]:
    """Evaluate each complete joint state, retaining cereal and open covariance."""
    if (
        not weights
        or any(type(w) is not Fraction or w < 0 for w in weights)
        or sum(weights, Fraction()) != 1
        or not scenarios
    ):
        raise ValueError(
            "a nonempty normalized area and nonempty joint scenarios are required"
        )
    results = []
    for scenario in scenarios:
        if len(scenario) != len(weights):
            raise ValueError("each scenario must cover the declared fixed area")
        cereal = other = Fraction()
        for weight, cell in zip(weights, scenario, strict=True):
            if (
                not isinstance(cell, Cell)
                or any(
                    type(x) is not Fraction or x < 0
                    for x in (
                        cell.cereal_before,
                        cell.other_before,
                        cell.cereal_after,
                        cell.other_after,
                    )
                )
                or cell.cereal_before + cell.other_before > 1
                or cell.cereal_after + cell.other_after > 1
            ):
                raise ValueError("each period needs compatible nested unit cover")
            cereal += weight * (cell.cereal_after - cell.cereal_before)
            other += weight * (cell.other_after - cell.other_before)
        results.append((cereal, other, cereal + other))
    return tuple(results)
