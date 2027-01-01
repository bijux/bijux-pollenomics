"""Finite settlement and cultivation covariances under a joint survey model."""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction

BinaryPair = tuple[bool, bool]
VectorPair = tuple[BinaryPair, BinaryPair]


@dataclass(frozen=True)
class SurveyState:
    """One weighted latent state on a fixed two-cell spatial frame."""

    stratum: str
    probability: Fraction
    settlement: tuple[bool, bool]
    agriculture: tuple[bool, bool]
    settlement_detected: tuple[bool, bool]
    agriculture_detected: tuple[bool, bool]


@dataclass(frozen=True)
class PairMoments:
    """True and observed first/second moments at two specified cells."""

    true_settlement: Fraction
    true_agriculture: Fraction
    true_pair: Fraction
    observed_settlement: Fraction
    observed_agriculture: Fraction
    observed_pair: Fraction

    @property
    def true_covariance(self) -> Fraction:
        """Return covariance on the true scientific indicators."""
        return self.true_pair - self.true_settlement * self.true_agriculture

    @property
    def observed_covariance(self) -> Fraction:
        """Return covariance on recorded indicators, not the latent process."""
        return self.observed_pair - self.observed_settlement * self.observed_agriculture


def pair_moments(states: tuple[SurveyState, ...], i: int, j: int) -> PairMoments:
    """Integrate a complete finite joint law on an ordered two-cell frame.

    Detection may be correlated across channels and cells. Each state preserves
    the relationship of its true indicators and detection indicators. This
    routine makes no independence assumption and estimates no probabilities.
    """
    if (
        not isinstance(states, tuple)
        or not states
        or any(not isinstance(s, SurveyState) for s in states)
        or type(i) is not int
        or type(j) is not int
        or i not in (0, 1)
        or j not in (0, 1)
    ):
        raise ValueError("a finite joint law and valid spatial indices are required")
    identities: set[tuple[object, ...]] = set()
    for state in states:
        if (
            type(state.stratum) is not str
            or not state.stratum
            or state.stratum != state.stratum.strip()
            or type(state.probability) is not Fraction
            or state.probability <= 0
            or any(
                not isinstance(vector, tuple)
                or len(vector) != 2
                or any(type(value) is not bool for value in vector)
                for vector in (
                    state.settlement,
                    state.agriculture,
                    state.settlement_detected,
                    state.agriculture_detected,
                )
            )
        ):
            raise ValueError(
                "canonical strata, positive weights and binary vectors required"
            )
        key = (
            state.stratum,
            state.settlement,
            state.agriculture,
            state.settlement_detected,
            state.agriculture_detected,
        )
        if key in identities:
            raise ValueError("each joint state must have one probability")
        identities.add(key)
    if sum((s.probability for s in states), Fraction()) != 1:
        raise ValueError("joint state probabilities must sum to one")

    def expectation(predicate: Callable[[SurveyState], bool]) -> Fraction:
        return sum((s.probability for s in states if predicate(s)), Fraction())

    return PairMoments(
        expectation(lambda s: s.settlement[i]),
        expectation(lambda s: s.agriculture[j]),
        expectation(lambda s: s.settlement[i] and s.agriculture[j]),
        expectation(lambda s: s.settlement[i] and s.settlement_detected[i]),
        expectation(lambda s: s.agriculture[j] and s.agriculture_detected[j]),
        expectation(
            lambda s: (
                s.settlement[i]
                and s.settlement_detected[i]
                and s.agriculture[j]
                and s.agriculture_detected[j]
            )
        ),
    )


def conditionally_separate(states: tuple[SurveyState, ...]) -> bool:
    """Check whether true vectors and detection vectors factor within each stratum."""
    pair_moments(states, 0, 0)
    totals: dict[str, Fraction] = defaultdict(Fraction)
    truth: dict[tuple[str, VectorPair], Fraction] = defaultdict(Fraction)
    detection: dict[tuple[str, VectorPair], Fraction] = defaultdict(Fraction)
    joint: dict[tuple[str, VectorPair, VectorPair], Fraction] = defaultdict(Fraction)
    for s in states:
        t = (s.settlement, s.agriculture)
        d = (s.settlement_detected, s.agriculture_detected)
        totals[s.stratum] += s.probability
        truth[s.stratum, t] += s.probability
        detection[s.stratum, d] += s.probability
        joint[s.stratum, t, d] += s.probability
    return all(
        joint[stratum, t, d] * totals[stratum] == true_weight * detector_weight
        for (stratum, t), true_weight in truth.items()
        for (other, d), detector_weight in detection.items()
        if stratum == other
    )
