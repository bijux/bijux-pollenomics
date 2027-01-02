"""Exact deletion influence for a fixed weighted mean, grouped by basin."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class WeightedRecord:
    """A bounded cover value and positive weight owned by one basin."""

    identity: str
    basin: str
    weight: Fraction
    value: Fraction


@dataclass(frozen=True, slots=True)
class Deletion:
    """Represented before/deleted means, signed influence, and sharp envelope."""

    full_mean: Fraction
    remaining_mean: Fraction
    influence: Fraction
    absolute_bound: Fraction
    removed_weight: Fraction
    total_weight: Fraction


def delete_basin(records: tuple[WeightedRecord, ...], basin: str) -> Deletion:
    """Remove all records owned by a basin, with no imputation.

    Values and positive weights are exact represented inputs; a physical basin
    relation and its statistical relevance require separate qualification.
    """
    if not records or not isinstance(basin, str) or not basin or basin != basin.strip():
        raise ValueError("named records and basin are required")
    if any(
        type(row) is not WeightedRecord
        or not isinstance(row.identity, str)
        or not row.identity
        or row.identity != row.identity.strip()
        or not isinstance(row.basin, str)
        or not row.basin
        or row.basin != row.basin.strip()
        or type(row.weight) is not Fraction
        or row.weight <= 0
        or type(row.value) is not Fraction
        or not 0 <= row.value <= 1
        for row in records
    ) or len({row.identity for row in records}) != len(records):
        raise ValueError(
            "distinct records need named basins, positive exact weights and unit values"
        )
    removed = tuple(row for row in records if row.basin == basin)
    kept = tuple(row for row in records if row.basin != basin)
    if not removed or not kept:
        raise ValueError("removed and remaining basin weights must be positive")
    total = sum((row.weight for row in records), Fraction())
    dropped = sum((row.weight for row in removed), Fraction())
    numerator = sum((row.weight * row.value for row in records), Fraction())
    dropped_numerator = sum((row.weight * row.value for row in removed), Fraction())
    full = numerator / total
    rest = (numerator - dropped_numerator) / (total - dropped)
    difference = rest - full
    return Deletion(full, rest, difference, dropped / total, dropped, total)
