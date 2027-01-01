"""Exact prevalence bounds under explicitly declared ascertainment models."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


def _probability(value: Fraction) -> bool:
    return isinstance(value, Fraction) and 0 <= value <= 1


@dataclass(frozen=True)
class PrevalenceBounds:
    """Sharp endpoints over the declared attainable calibration family."""

    lower: Fraction
    upper: Fraction


def selection_odds_bounds(
    observed_positive: Fraction, minimum_odds: Fraction, maximum_odds: Fraction
) -> PrevalenceBounds:
    """Invert truth-specific selection odds for a perfect observed outcome.

    The observed positive fraction is conditional on inclusion; the odds are
    positive ratios s1/s0, assumed attainable across the declared interval.
    No inference is made for unknown or zero selection probabilities.
    """
    if (
        not _probability(observed_positive)
        or not isinstance(minimum_odds, Fraction)
        or not isinstance(maximum_odds, Fraction)
        or not 0 < minimum_odds <= maximum_odds
    ):
        raise ValueError(
            "positive finite selection odds and an exact proportion are required"
        )
    q = observed_positive
    return PrevalenceBounds(
        q / (q + maximum_odds * (1 - q)),
        q / (q + minimum_odds * (1 - q)),
    )


def calibration_bounds(
    observed_positive: Fraction,
    calibration_family: tuple[tuple[Fraction, Fraction], ...],
) -> PrevalenceBounds:
    """Bound prevalence over a finite joint sensitivity/specificity family.

    Both values refer to the same state; no independent marginal combinations
    are invented. A matching uninformative test admits every prevalence.
    An incompatible state is excluded; no feasible state is an error.
    """
    if (
        not _probability(observed_positive)
        or not calibration_family
        or any(
            not _probability(sensitivity) or not _probability(specificity)
            for sensitivity, specificity in calibration_family
        )
    ):
        raise ValueError(
            "a proportion and nonempty joint calibration family are required"
        )
    q = observed_positive
    feasible: list[Fraction] = []
    for sensitivity, specificity in calibration_family:
        denominator = sensitivity + specificity - 1
        numerator = q + specificity - 1
        if denominator == 0:
            if numerator == 0:
                feasible.extend((Fraction(0), Fraction(1)))
            continue
        prevalence = numerator / denominator
        if 0 <= prevalence <= 1:
            feasible.append(prevalence)
    if not feasible:
        raise ValueError(
            "no joint calibration state is compatible with the observation"
        )
    return PrevalenceBounds(min(feasible), max(feasible))


def detection_bounds(
    observed_positive: Fraction,
    minimum_detection: Fraction,
    maximum_detection: Fraction,
) -> PrevalenceBounds:
    """Invert q=prevalence*s over an attainable detection interval.

    Detection is conditional on presence, not conditional on source
    availability. At zero efficiency, a zero observation leaves prevalence
    unidentified. Probabilities and bounds do not establish vegetation cover.
    """
    if (
        any(
            not _probability(value)
            for value in (observed_positive, minimum_detection, maximum_detection)
        )
        or minimum_detection > maximum_detection
    ):
        raise ValueError(
            "ordered detection probabilities and an exact proportion are required"
        )
    q = observed_positive
    if q > maximum_detection:
        raise ValueError("detection interval is incompatible with the observation")
    if q == 0:
        return PrevalenceBounds(
            Fraction(0), Fraction(1) if minimum_detection == 0 else Fraction(0)
        )
    lower = q / maximum_detection
    upper = (
        min(Fraction(1), q / minimum_detection)
        if minimum_detection > 0
        else Fraction(1)
    )
    return PrevalenceBounds(lower, upper)
