"""Test minimal exclusions against exhaustive finite controls."""

from fractions import Fraction
from itertools import combinations, product

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.exclusion_witness import (
    CellChange,
    minimum_exclusion,
)


def test_minimum_matches_exhaustive_signed_rosters() -> None:
    """For every small signed roster, no smaller removal reverses the sign."""
    for changes in product(range(-2, 3), repeat=4):
        rows = tuple(
            CellChange(str(i), Fraction(i + 1), Fraction(x))
            for i, x in enumerate(changes)
        )
        original = sum(row.weight * row.change for row in rows)
        witness = minimum_exclusion(rows)
        possible = []
        for n in range(1, len(rows)):
            for removed in combinations(rows, n):
                remaining = original - sum(row.weight * row.change for row in removed)
                if original * remaining < 0:
                    possible.append(n)
        assert (len(witness) if witness is not None else None) == (
            min(possible) if possible else None
        )
        if witness is not None:
            retained = sum(
                row.weight * row.change for row in rows if row.key not in witness
            )
            assert original * retained < 0


def test_invalid_keys_and_weights_are_refused() -> None:
    """A source roster cannot silently merge duplicate or zero-weight cells."""
    with pytest.raises(ValueError):
        minimum_exclusion(
            (
                CellChange("a", Fraction(1), Fraction(1)),
                CellChange("a", Fraction(1), Fraction(-1)),
            )
        )
    with pytest.raises(ValueError):
        minimum_exclusion((CellChange("a", Fraction(0), Fraction(1)),))


def test_float_values_are_not_silently_accepted() -> None:
    """The exact certificate cannot silently fall back to binary float arithmetic."""
    with pytest.raises(ValueError):
        minimum_exclusion((CellChange("a", 1.0, Fraction(1)),))  # type: ignore[arg-type]
