"""Numerical admission for directly rounded and weighted count compositions.

These checks establish a numerical relationship to supplied operands, not their
source authority. A source owner must bind the operands to its own evidence.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
import math

from .contracts import ValidationRefusal, finite_number, required_identity


def _refuse(message: str) -> None:
    raise ValidationRefusal("unclosed_composition", message)


@dataclass(frozen=True)
class WeightedCountAdmission:
    """Represented values, an exact closed reference and their signed residual."""

    values: tuple[tuple[str, float], ...]
    reference: tuple[tuple[str, Fraction], ...]
    signed_mass_residual: Fraction
    absolute_component_error: Fraction
    profile: str


def _values(value: Mapping[str, float]) -> dict[str, float]:
    if not value:
        _refuse("A composition requires an explicit nonempty taxon axis")
    result = {
        required_identity(key): finite_number(item) for key, item in value.items()
    }
    if any(item < 0 or item > 1 for item in result.values()):
        _refuse("Composition fractions must be within zero and one")
    return dict(sorted(result.items()))


def admit_direct_composition(value: Mapping[str, float]) -> Fraction:
    """Require compatibility with directly rounded nonnegative closed values.

    Midpoint cells are conservative outer bounds, including ties. This does not
    establish that the source actually performed a direct rounding operation.
    """
    values = _values(value)
    low = Fraction()
    high = Fraction()
    for item in values.values():
        exact = Fraction.from_float(item)
        previous = Fraction.from_float(math.nextafter(item, -math.inf))
        following = Fraction.from_float(math.nextafter(item, math.inf))
        low += max(Fraction(), (previous + exact) / 2)
        high += min(Fraction(1), (exact + following) / 2)
    residual = sum((Fraction.from_float(x) for x in values.values()), Fraction()) - 1
    if not low <= 1 <= high:
        _refuse(
            f"Direct rounding cannot close the composition; signed residual {float(residual):.17g}"
        )
    return residual


def admit_weighted_counts(
    value: Mapping[str, float],
    *,
    counts: Mapping[str, Mapping[str, int]],
    weights: Mapping[str, float],
) -> WeightedCountAdmission:
    """Verify a left-fold binary64 weighted mixture of exact count fractions.

    Each owner has one complete integer count vector. Represented, nonnegative
    weights are treated as the declared coefficients. Exact rational references
    are conditional on those operands; no source identity is inferred here.
    """
    values = _values(value)
    if not counts or set(counts) != set(weights):
        _refuse("Weighted operands require matching nonempty owner identities")
    owners = sorted(required_identity(key) for key in counts)
    coefficients = {key: finite_number(weights[key]) for key in owners}
    if any(x < 0 for x in coefficients.values()):
        _refuse("Weighted count coefficients must be nonnegative")
    coefficient_sum = 0.0
    for key in owners:
        coefficient_sum += coefficients[key]
    if not math.isfinite(coefficient_sum) or coefficient_sum <= 0:
        _refuse("Weighted count coefficients require a finite positive sum")
    rational_weights = {key: Fraction.from_float(coefficients[key]) for key in owners}
    rational_total = sum(rational_weights.values(), Fraction())
    totals: dict[str, int] = {}
    for key in owners:
        row = counts[key]
        if set(row) != set(values) or any(
            type(x) is not int or x < 0 for x in row.values()
        ):
            _refuse(
                "Each weighted owner needs nonnegative integer counts on the exact axis"
            )
        total = sum(row.values())
        if not 0 < total <= 2**53:
            _refuse(
                "Each weighted owner needs a positive exactly representable count total"
            )
        totals[key] = total
    reference: dict[str, Fraction] = {}
    errors = []
    for taxon, actual in values.items():
        represented_sum = 0.0
        for owner in owners:
            represented_sum += (counts[owner][taxon] / totals[owner]) * coefficients[
                owner
            ]
        if represented_sum / coefficient_sum != actual:
            _refuse(
                "Weighted composition differs from the declared binary64 construction"
            )
        ideal = (
            sum(
                (
                    rational_weights[owner]
                    * Fraction(counts[owner][taxon], totals[owner])
                    for owner in owners
                ),
                Fraction(),
            )
            / rational_total
        )
        reference[taxon] = ideal
        errors.append(Fraction.from_float(actual) - ideal)
    if sum(reference.values(), Fraction()) != 1:
        _refuse("Weighted source reference does not close")
    return WeightedCountAdmission(
        tuple(values.items()),
        tuple(reference.items()),
        sum(errors, Fraction()),
        sum(map(abs, errors), Fraction()),
        "weighted-counts-left-fold-binary64.v1",
    )
