"""Exact finite null calibration for searched alternative-specific parameters."""

from collections.abc import Mapping, Sequence
from fractions import Fraction


def _distribution(law: Mapping[str, Fraction], outcomes: set[str]) -> None:
    if (
        set(law) != outcomes
        or any(type(p) is not Fraction or p < 0 for p in law.values())
        or sum(law.values(), Fraction(0)) != 1
    ):
        raise ValueError("Each null law must be normalized on the same outcome space")


def searched_statistic(
    outcomes: Sequence[str], scores: Sequence[Mapping[str, Fraction]]
) -> dict[str, Fraction]:
    """Maximize the declared score over every admitted alternative parameter."""
    space = set(outcomes)
    if not space or len(space) != len(outcomes) or not scores:
        raise ValueError("Distinct outcomes and at least one alternative are required")
    if any(
        set(score) != space
        or any(type(value) is not Fraction for value in score.values())
        for score in scores
    ):
        raise ValueError("Every alternative must score the complete outcome space")
    return {outcome: max(score[outcome] for score in scores) for outcome in outcomes}


def supremum_tail_probabilities(
    statistic: Mapping[str, Fraction], null_laws: Sequence[Mapping[str, Fraction]]
) -> dict[str, Fraction]:
    """Return valid conservative p-values against all declared finite null laws.

    Ties are included in the upper tail. The null family must be exhaustive for
    the intended inference; this routine does not qualify its scientific model.
    """
    outcomes = set(statistic)
    if (
        not outcomes
        or not null_laws
        or any(type(value) is not Fraction for value in statistic.values())
    ):
        raise ValueError(
            "Finite exact statistics and at least one null law are required"
        )
    for law in null_laws:
        _distribution(law, outcomes)
    return {
        observed: max(
            sum((law[x] for x in outcomes if statistic[x] >= threshold), Fraction())
            for law in null_laws
        )
        for observed, threshold in statistic.items()
    }


def rejection_probability(
    p_values: Mapping[str, Fraction], law: Mapping[str, Fraction], alpha: Fraction
) -> Fraction:
    """Evaluate the deterministic inclusive-threshold rejection probability."""
    if type(alpha) is not Fraction or not 0 <= alpha <= 1:
        raise ValueError("The significance level must lie in [0, 1]")
    outcomes = set(p_values)
    if not outcomes or any(
        type(p) is not Fraction or not 0 <= p <= 1 for p in p_values.values()
    ):
        raise ValueError("Exact unit-interval p-values are required")
    _distribution(law, outcomes)
    return sum((law[x] for x in outcomes if p_values[x] <= alpha), Fraction())


def conditional_probability(
    law: Mapping[str, Fraction], condition: set[str], event: set[str]
) -> Fraction:
    """Compute an exact conditional event probability on the declared space."""
    outcomes = set(law)
    if not outcomes or not condition <= outcomes or not event <= outcomes:
        raise ValueError("Condition and event must belong to a nonempty sample space")
    _distribution(law, outcomes)
    denominator = sum((law[x] for x in condition), Fraction())
    if not denominator:
        raise ValueError("The conditioning event has zero probability")
    return sum((law[x] for x in condition & event), Fraction()) / denominator
