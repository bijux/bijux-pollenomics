"""Exact equal-moment controls for a conditional nonlinear cover coordinate."""

from __future__ import annotations

from fractions import Fraction


def compare_positive_laws(
    mean: Fraction, variance: Fraction, focal_weight: Fraction, other_weight: Fraction
) -> dict[str, object]:
    """Compare two positive laws with the same moments, holding other weights fixed."""
    if min(mean, variance, focal_weight, other_weight) <= 0:
        raise ValueError(
            "A positive mean, variance and both cover weights are required"
        )

    lower_distance = mean / 2

    def two_atoms(target_variance: Fraction) -> list[tuple[Fraction, Fraction]]:
        upper_distance = target_variance / lower_distance
        span = lower_distance + upper_distance
        return [
            (mean - lower_distance, upper_distance / span),
            (mean + upper_distance, lower_distance / span),
        ]

    laws = (
        two_atoms(variance),
        [(mean, Fraction(1, 2))]
        + [(value, weight / 2) for value, weight in two_atoms(2 * variance)],
    )
    outcomes: list[Fraction] = []
    summaries: list[dict[str, object]] = []
    for law in laws:
        assert sum(weight for _, weight in law) == 1
        assert sum(value * weight for value, weight in law) == mean
        assert sum((value - mean) ** 2 * weight for value, weight in law) == variance
        expected = sum(
            (
                weight * focal_weight / (focal_weight + other_weight * value)
                for value, weight in law
            ),
            Fraction(0),
        )
        outcomes.append(expected)
        summaries.append(
            {
                "atoms": [
                    {"ppe": str(value), "probability": str(weight)}
                    for value, weight in law
                ],
                "expected_cover": str(expected),
                "expected_cover_display": float(expected),
            }
        )
    return {
        "ppe_mean": str(mean),
        "ppe_variance": str(variance),
        "corrected_count_weight_without_focal_ppe": str(focal_weight),
        "fixed_other_taxon_weight": str(other_weight),
        "laws": summaries,
        "range_over_these_two_laws": [str(min(outcomes)), str(max(outcomes))],
        "absolute_difference": str(abs(outcomes[0] - outcomes[1])),
        "absolute_difference_display": float(abs(outcomes[0] - outcomes[1])),
    }
