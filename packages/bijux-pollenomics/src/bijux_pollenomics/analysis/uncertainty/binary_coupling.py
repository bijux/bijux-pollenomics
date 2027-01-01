"""Exact binary-marginal transport bounds with primal and dual witnesses."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Bound:
    """Objective, joint table (00,01,10,11), and row/column duals."""

    value: Fraction
    joint: tuple[Fraction, Fraction, Fraction, Fraction]
    dual: tuple[Fraction, Fraction, Fraction, Fraction]


def threshold_event(
    first: tuple[Fraction, Fraction],
    second: tuple[Fraction, Fraction],
    threshold: Fraction,
    *,
    strict: bool,
) -> tuple[bool, bool, bool, bool]:
    """Define a sum event using the explicitly declared threshold convention."""
    if (
        len(first) != 2
        or len(second) != 2
        or any(type(v) is not Fraction for v in (*first, *second, threshold))
        or type(strict) is not bool
    ):
        raise ValueError(
            "two exact supports and an explicit threshold convention required"
        )
    return tuple(
        (x + y > threshold if strict else x + y >= threshold)
        for x in first
        for y in second
    )  # type: ignore[return-value]


def coupling_bounds(
    first_one: Fraction,
    second_one: Fraction,
    event: tuple[bool, bool, bool, bool],
) -> tuple[Bound, Bound]:
    """Attain sharp event bounds and dual certificates for binary marginals."""
    if (
        any(type(v) is not Fraction or not 0 <= v <= 1 for v in (first_one, second_one))
        or len(event) != 4
        or any(type(v) is not bool for v in event)
    ):
        raise ValueError("valid exact binary marginals and event mask required")
    p, q = first_one, second_one
    costs = tuple(Fraction(value) for value in event)
    lo, hi = max(Fraction(0), p + q - 1), min(p, q)

    def table(t: Fraction) -> tuple[Fraction, Fraction, Fraction, Fraction]:
        return (1 - p - q + t, q - t, p - t, t)

    def lower_dual(
        c: tuple[Fraction, ...],
    ) -> tuple[Fraction, Fraction, Fraction, Fraction]:
        c00, c01, c10, c11 = c
        k = c00 - c01 - c10 + c11
        if k >= 0 and p + q > 1:
            return (c00 - k, c10, Fraction(0), c01 - c00 + k)
        if k >= 0:
            return (c00, c10, Fraction(0), c01 - c00)
        if p <= q:
            return (c00, c10 + k, Fraction(0), c01 - c00)
        return (c00, c10, Fraction(0), c01 - c00 + k)

    def result(
        t: Fraction, dual: tuple[Fraction, Fraction, Fraction, Fraction]
    ) -> Bound:
        joint = table(t)
        return Bound(
            sum((a * b for a, b in zip(joint, costs, strict=True)), Fraction(0)),
            joint,
            dual,
        )

    slope = costs[0] - costs[1] - costs[2] + costs[3]
    lower_t, upper_t = (lo, hi) if slope >= 0 else (hi, lo)
    lower = result(lower_t, lower_dual(costs))
    upper = result(upper_t, tuple(-v for v in lower_dual(tuple(-v for v in costs))))  # type: ignore[arg-type]
    return lower, upper


def weighted_bounds(
    models: tuple[
        tuple[Fraction, Fraction, Fraction, tuple[bool, bool, bool, bool]], ...
    ],
) -> tuple[Fraction, Fraction, tuple[Bound, ...], tuple[Bound, ...]]:
    """Bound a fixed mixture with independently admitted conditional couplings."""
    if (
        not models
        or any(type(weight) is not Fraction or weight < 0 for weight, _, _, _ in models)
        or sum((weight for weight, _, _, _ in models), Fraction(0)) != 1
    ):
        raise ValueError("nonnegative exact model weights must sum to one")
    bounds = tuple(coupling_bounds(p, q, event) for _, p, q, event in models)
    lower = tuple(bound[0] for bound in bounds)
    upper = tuple(bound[1] for bound in bounds)
    return (
        sum(
            (
                model[0] * bound.value
                for model, bound in zip(models, lower, strict=True)
            ),
            Fraction(0),
        ),
        sum(
            (
                model[0] * bound.value
                for model, bound in zip(models, upper, strict=True)
            ),
            Fraction(0),
        ),
        lower,
        upper,
    )


@dataclass(frozen=True, slots=True)
class DifferenceVariance:
    """Attainable variance extrema and an independent-coupling comparison."""

    minimum: Fraction
    maximum: Fraction
    independent: Fraction
    minimum_joint: tuple[Fraction, Fraction, Fraction, Fraction]
    maximum_joint: tuple[Fraction, Fraction, Fraction, Fraction]
    independent_joint: tuple[Fraction, Fraction, Fraction, Fraction]


def difference_variance_bounds(
    first_one: Fraction, second_one: Fraction
) -> DifferenceVariance:
    """Bound Var(X-Y) over all joint laws with two binary marginals."""
    lower, upper = coupling_bounds(first_one, second_one, (False, False, False, True))
    p, q = first_one, second_one
    independent_t = p * q
    independent_joint = ((1 - p) * (1 - q), (1 - p) * q, p * (1 - q), independent_t)

    def variance(t: Fraction) -> Fraction:
        return p + q - 2 * t - (p - q) ** 2

    return DifferenceVariance(
        variance(upper.value),
        variance(lower.value),
        variance(independent_t),
        upper.joint,
        lower.joint,
        independent_joint,
    )
