"""A conditional represented-decimal witness for the European RPP synthesis."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
import re


@dataclass(frozen=True)
class Estimate:
    """One source cell, with study and reported uncertainty labels preserved."""

    cell: str
    study: str
    uncertainty_label: str
    value: Fraction
    uncertainty: Fraction


def matching_groups(
    candidates: list[Estimate],
    mean: Fraction,
    rounded_se: Fraction,
    half_unit: Fraction,
) -> list[tuple[Estimate, ...]]:
    """Find six-cell matches under the stated zero-covariance calculation.

    The SE must fall in the half-open interval [reported - half_unit,
    reported + half_unit). A match does not establish which studies the author
    selected or that uncertainties are independent or comparable.
    """
    if (
        len({item.cell for item in candidates}) != len(candidates)
        or any(
            not item.cell or item.value < 0 or item.uncertainty < 0
            for item in candidates
        )
        or mean < 0
        or half_unit <= 0
        or rounded_se < half_unit
    ):
        raise ValueError("Invalid or duplicate synthesis candidates")
    lower = (rounded_se - half_unit) ** 2 * 36
    upper = (rounded_se + half_unit) ** 2 * 36
    return [
        group
        for group in combinations(candidates, 6)
        if sum((item.value for item in group), Fraction()) == mean * 6
        and lower <= sum((item.uncertainty**2 for item in group), Fraction()) < upper
    ]


def literal_estimate(cell: str, study: str, label: str, value: str) -> Estimate:
    """Parse the explicitly decimal `estimate ± uncertainty` source form."""
    match = re.fullmatch(
        r"\s*([0-9]+(?:\.[0-9]+)?)\s*±\s*([0-9]+(?:\.[0-9]+)?)\s*", value
    )
    if match is None or not study.strip():
        raise ValueError("Unsupported or unlabelled source estimate")
    return Estimate(
        cell, study.strip(), label.strip(), Fraction(match[1]), Fraction(match[2])
    )
