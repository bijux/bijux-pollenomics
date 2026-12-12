"""Exact conditional diagnostics for signed cover and a simple forward map."""

from __future__ import annotations

from fractions import Fraction
from typing import TypedDict


class ConditioningResult(TypedDict):
    """Exact signed and positive-clamp quantities on one taxon axis."""

    signed_sum: Fraction
    negative_mass: Fraction
    positive_mass: Fraction
    conditioned: tuple[Fraction, ...]
    l1_distance: Fraction


class AdditiveResult(TypedDict):
    """Conditional additive-forward residual and exact simplex bound."""

    signed_inverse: tuple[Fraction, ...]
    negative_mass: Fraction
    conditioned: tuple[Fraction, ...]
    residual: Fraction
    minimum_l1: Fraction


def conditioning(raw: tuple[Fraction, ...]) -> ConditioningResult:
    """Describe positive-clamp closure without assuming the signed sum is one."""
    if not raw or any(type(value) is not Fraction for value in raw):
        raise ValueError("A nonempty exact rational signed vector is required")
    negative = sum((-value for value in raw if value < 0), Fraction())
    positive = sum((value for value in raw if value > 0), Fraction())
    if positive <= 0:
        raise ValueError("Positive mass is required for conditioning")
    conditioned = tuple(max(value, Fraction()) / positive for value in raw)
    distance = sum(
        (abs(a - b) for a, b in zip(raw, conditioned, strict=True)), Fraction()
    )
    if distance != negative + abs(positive - 1):
        raise ArithmeticError("Signed conditioning identity differs")
    return {
        "signed_sum": sum(raw, Fraction()),
        "negative_mass": negative,
        "positive_mass": positive,
        "conditioned": conditioned,
        "l1_distance": distance,
    }


def additive_forward_l1(
    target: tuple[Fraction, ...],
    background: tuple[Fraction, ...],
    candidate: tuple[Fraction, ...],
) -> AdditiveResult:
    """Check the separate normalized additive-background simplex problem.

    This does not model taxon-specific responses or certify a likelihood fit.
    """
    if not target or len(target) != len(background) or len(target) != len(candidate):
        raise ValueError("Matching nonempty taxon axes are required")
    if any(
        type(value) is not Fraction or value < 0
        for row in (target, background, candidate)
        for value in row
    ):
        raise ValueError("Exact nonnegative inputs are required")
    if sum(target, Fraction()) != 1 or sum(candidate, Fraction()) != 1:
        raise ValueError("Target and candidate must be exactly closed")
    denominator = 1 + sum(background, Fraction())
    signed = tuple(
        denominator * value - offset
        for value, offset in zip(target, background, strict=True)
    )
    result = conditioning(signed)
    negative = result["negative_mass"]
    assert isinstance(negative, Fraction)
    forward = tuple(
        (value + offset) / denominator
        for value, offset in zip(candidate, background, strict=True)
    )
    residual = sum(
        (abs(a - b) for a, b in zip(forward, target, strict=True)), Fraction()
    )
    lower_bound = 2 * negative / denominator
    if residual < lower_bound:
        raise ArithmeticError("Simplex residual violates the conditional L1 bound")
    return {
        "signed_inverse": signed,
        "negative_mass": negative,
        "conditioned": result["conditioned"],
        "residual": residual,
        "minimum_l1": lower_bound,
    }
