"""Exact controls for survey-mediated spatial association."""

from fractions import Fraction as Q
from itertools import product

import pytest

from bijux_pollenomics.analysis.archaeology.survey_covariance import (
    SurveyState,
    conditionally_separate,
    pair_moments,
)


def common_survey() -> tuple[SurveyState, ...]:
    """Independent scientific indicators, one shared survey variable."""
    return tuple(
        SurveyState(
            "high" if surveyed else "low",
            Q(1, 32),
            (s0, s1),
            (a0, a1),
            (surveyed, surveyed),
            (surveyed, surveyed),
        )
        for surveyed, s0, s1, a0, a1 in product((False, True), repeat=5)
    )


def observed_law(states: tuple[SurveyState, ...]) -> dict[tuple[bool, ...], Q]:
    """Independently aggregate the complete recorded four-bit law."""
    result: dict[tuple[bool, ...], Q] = {}
    for s in states:
        outcome = tuple(
            a and b
            for a, b in zip(
                s.settlement + s.agriculture,
                s.settlement_detected + s.agriculture_detected,
                strict=True,
            )
        )
        result[outcome] = result.get(outcome, Q(0)) + s.probability
    return result


def test_common_survey_can_create_apparent_association() -> None:
    states = common_survey()
    result = pair_moments(states, 0, 1)
    assert conditionally_separate(states)
    assert (result.true_settlement, result.true_agriculture, result.true_pair) == (
        Q(1, 2),
        Q(1, 2),
        Q(1, 4),
    )
    assert result.true_covariance == 0
    assert (
        result.observed_settlement,
        result.observed_agriculture,
        result.observed_pair,
    ) == (Q(1, 4), Q(1, 4), Q(1, 8))
    assert result.observed_covariance == Q(1, 16)


def test_cluster_and_survey_can_have_the_identical_full_observed_law() -> None:
    yes, no = (True, True), (False, False)
    surveying = (
        SurveyState("all", Q(1, 2), yes, yes, yes, yes),
        SurveyState("all", Q(1, 2), yes, yes, no, no),
    )
    clustered = (
        SurveyState("all", Q(1, 2), yes, yes, yes, yes),
        SurveyState("all", Q(1, 2), no, no, yes, yes),
    )
    assert observed_law(surveying) == observed_law(clustered)
    assert pair_moments(surveying, 0, 1).true_covariance == 0
    assert pair_moments(clustered, 0, 1).true_covariance == Q(1, 4)
    assert conditionally_separate(surveying) and conditionally_separate(clustered)
    dependent = (
        SurveyState("all", Q(1, 2), yes, yes, yes, yes),
        SurveyState("all", Q(1, 2), no, no, no, no),
    )
    assert not conditionally_separate(dependent)


def test_positive_known_detection_identifies_declared_pair() -> None:
    states = tuple(
        SurveyState(
            "all",
            Q(1, 32),
            (cluster, cluster),
            (cluster, cluster),
            (ds0, ds1),
            (da0, da1),
        )
        for cluster, ds0, ds1, da0, da1 in product((False, True), repeat=5)
    )
    moments = pair_moments(states, 0, 1)
    assert conditionally_separate(states)
    assert moments.observed_pair / Q(1, 4) == moments.true_pair == Q(1, 2)
    assert moments.observed_settlement / Q(1, 2) == moments.true_settlement
    assert moments.observed_agriculture / Q(1, 2) == moments.true_agriculture
    assert moments.true_covariance == Q(1, 4)


def test_empty_bad_weights_or_streams_are_refused() -> None:
    with pytest.raises(ValueError):
        pair_moments((), 0, 1)
    with pytest.raises(ValueError):
        pair_moments(iter(common_survey()), 0, 1)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        pair_moments(common_survey()[:-1], 0, 1)
    with pytest.raises(ValueError):
        pair_moments(common_survey(), 0, 2)
