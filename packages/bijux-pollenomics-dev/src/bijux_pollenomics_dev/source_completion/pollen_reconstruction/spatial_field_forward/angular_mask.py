"""Finite angular-mask bounds under one shared exact transport measure."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path


@dataclass(frozen=True)
class MaskExtremes:
    """Extremal weighted means and allocations for a fixed retained mass."""

    minimum: Fraction
    maximum: Fraction
    minimum_allocation: tuple[Fraction, ...]
    maximum_allocation: tuple[Fraction, ...]


def mask_extremes(
    capacities: tuple[Fraction, ...],
    coefficients: tuple[Fraction, ...],
    retained: Fraction,
) -> MaskExtremes:
    """Fill lowest/highest coefficients first; the last sector may be partial.

    Coefficients may be signed, including a combined taxon contrast. A single
    allocation must apply to the entire contrast. These are finite-sector
    transport-mass bounds, not a statement about a spatial shoreline or disk.
    """
    if not capacities or len(capacities) != len(coefficients):
        raise ValueError(
            "Sector capacities and coefficients require the same nonempty axis"
        )
    if not all(isinstance(v, Fraction) for v in (*capacities, *coefficients, retained)):
        raise ValueError("Sector inputs must be exact fractions")
    if any(value < 0 for value in capacities) or not 0 < retained <= sum(capacities):
        raise ValueError(
            "Retained mass must be positive and within total sector capacity"
        )

    def fill(reverse: bool) -> tuple[Fraction, tuple[Fraction, ...]]:
        allocation = [Fraction(0)] * len(capacities)
        remaining = retained
        for index in sorted(
            range(len(capacities)), key=coefficients.__getitem__, reverse=reverse
        ):
            value = min(capacities[index], remaining)
            allocation[index] = value
            remaining -= value
        mean = (
            sum(
                (x * y for x, y in zip(allocation, coefficients, strict=True)),
                Fraction(0),
            )
            / retained
        )
        return mean, tuple(allocation)

    low, low_allocation = fill(False)
    high, high_allocation = fill(True)
    return MaskExtremes(low, high, low_allocation, high_allocation)


def checked_mask_extremes(
    capacities: tuple[Fraction, ...],
    coefficients: tuple[Fraction, ...],
    retained: Fraction,
    checker: Path,
) -> MaskExtremes:
    """Certify the actual finite common-mask result against a dual threshold.

    Source identity and exact sector-to-transport interpretation are caller
    premises. The finite checker does not establish a shoreline, a disk-wide
    result, or that area fractions equal transport fractions.
    """
    import json
    import math
    import subprocess

    result = mask_extremes(capacities, coefficients, retained)
    allocations = (result.minimum_allocation, result.maximum_allocation)
    if any(
        len(allocation) != len(capacities)
        or any(not isinstance(value, Fraction) for value in allocation)
        for allocation in allocations
    ):
        raise ValueError("Mask allocation does not match the sector axis")
    mass_scale = math.lcm(
        *(
            value.denominator
            for value in (*capacities, retained, *allocations[0], *allocations[1])
        )
    )
    score_scale = math.lcm(*(v.denominator for v in coefficients))
    requests = []
    for negate, allocation, output in (
        (True, result.minimum_allocation, result.minimum),
        (False, result.maximum_allocation, result.maximum),
    ):
        if not isinstance(output, Fraction):
            raise ValueError("Mask output must be an exact fraction")
        if (
            sum(
                (x * y for x, y in zip(allocation, coefficients, strict=True)),
                Fraction(),
            )
            != output * retained
        ):
            raise ValueError("Mask output differs from its selected allocation")
        signed = tuple(-value if negate else value for value in coefficients)
        chosen = [int(value * mass_scale) for value in allocation]
        scaled_scores = [int(value * score_scale) for value in signed]
        positive_scores = [
            score
            for score, amount in zip(scaled_scores, chosen, strict=True)
            if amount > 0
        ]
        if not positive_scores:
            raise ValueError("Positive retained mass requires a selected sector")
        requests.append(
            {
                "sectors": [
                    {
                        "capacity": int(capacity * mass_scale),
                        "coefficient": score,
                        "selected": amount,
                    }
                    for capacity, score, amount in zip(
                        capacities, scaled_scores, chosen, strict=True
                    )
                ],
                "mass": int(retained * mass_scale),
                "threshold": min(positive_scores),
            }
        )
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(requests).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal common-mask checker refused the selected allocations")
    return result
