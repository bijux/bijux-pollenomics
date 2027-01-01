"""Exact finite calibration designs for two declared productivity contrasts.

This intentionally narrow diagonal-information model is a conditional design
comparison. It does not infer independence, cost or calibration from a lake name.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import math


@dataclass(frozen=True)
class CalibrationOption:
    """One source-identified repeatable option and its declared information."""

    source_id: str
    cost: Fraction
    information: tuple[Fraction, Fraction]
    max_count: int

    def __post_init__(self) -> None:
        if not self.source_id.strip():
            raise ValueError("source identity must be nonempty")
        if type(self.cost) is not Fraction or self.cost <= 0:
            raise ValueError("cost must be a positive exact fraction")
        if len(self.information) != 2 or any(
            type(value) is not Fraction or value < 0 for value in self.information
        ):
            raise ValueError("two nonnegative exact information values are required")
        if type(self.max_count) is not int or self.max_count < 0:
            raise ValueError("max_count must be a nonnegative integer")


@dataclass(frozen=True)
class DesignWitness:
    """One feasible count vector with its exact cost and diagonal information."""

    counts: tuple[int, ...]
    cost: Fraction
    information: tuple[Fraction, Fraction]

    @property
    def weakest_information(self) -> Fraction:
        """Smallest eigenvalue on the declared two-coordinate tangent space."""
        return min(self.information)

    @property
    def first_contrast_variance(self) -> Fraction | None:
        """Variance for the first coordinate, including an identifiable singular case."""
        first = self.information[0]
        return None if first == 0 else 1 / first


@dataclass(frozen=True)
class DesignComparison:
    """Exhaustive witnesses for two distinct objectives under the same budget."""

    source_ids: tuple[str, ...]
    feasible: tuple[DesignWitness, ...]
    maximin: tuple[DesignWitness, ...]
    first_contrast: tuple[DesignWitness, ...]


def compare_designs(
    options: tuple[CalibrationOption, ...], *, budget: Fraction
) -> DesignComparison:
    """Enumerate every bounded allocation with additive diagonal information.

    Independent repeatability and information additivity are assumptions of
    this model, not conclusions from a count or a source identifier. A zero
    weakest eigenvalue means a direction is not identified. The first contrast
    can still be estimable when the second direction is unobservable.
    """
    if not options or len({option.source_id for option in options}) != len(options):
        raise ValueError("options must have nonempty unique source identities")
    if type(budget) is not Fraction or budget < 0:
        raise ValueError("budget must be a nonnegative exact fraction")
    number_of_allocations = math.prod(option.max_count + 1 for option in options)
    if number_of_allocations > 100_000:
        raise ValueError("finite design region exceeds the enumeration limit")
    feasible = []
    for counts in product(*(range(option.max_count + 1) for option in options)):
        cost = sum(
            (
                option.cost * count
                for option, count in zip(options, counts, strict=True)
            ),
            Fraction(0),
        )
        if cost > budget:
            continue
        information = tuple(
            sum(
                (
                    option.information[axis] * count
                    for option, count in zip(options, counts, strict=True)
                ),
                Fraction(0),
            )
            for axis in range(2)
        )
        feasible.append(DesignWitness(counts, cost, (information[0], information[1])))
    # The zero allocation is always feasible for a nonnegative budget.
    best_minimum = max(witness.weakest_information for witness in feasible)
    maximin = tuple(
        witness for witness in feasible if witness.weakest_information == best_minimum
    )
    identifiable = tuple(
        witness for witness in feasible if witness.first_contrast_variance is not None
    )
    if identifiable:
        best_first = max(witness.information[0] for witness in identifiable)
        first_contrast = tuple(
            witness for witness in identifiable if witness.information[0] == best_first
        )
    else:
        first_contrast = ()
    return DesignComparison(
        source_ids=tuple(option.source_id for option in options),
        feasible=tuple(feasible),
        maximin=maximin,
        first_contrast=first_contrast,
    )
