"""Check finite decision comparisons against exhaustive rules."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.experiments import (
    bayes_optimal_risk,
    exhaustive_rule_risks,
    garble,
)


def test_grouped_taxa_are_a_parameter_independent_garbling() -> None:
    fine = ((F(1, 2), F(1, 2), F(0)), (F(0), F(1, 2), F(1, 2)))
    grouping = ((F(1), F(0)), (F(1), F(0)), (F(0), F(1)))
    coarse = garble(fine, grouping)
    assert coarse == ((F(1), F(0)), (F(1, 2), F(1, 2)))
    prior = (F(1, 2), F(1, 2))
    losses = ((F(0), F(1)), (F(1), F(0)))
    assert (
        bayes_optimal_risk(fine, prior, losses)
        == min(exhaustive_rule_risks(fine, prior, losses))
        == F(1, 4)
    )
    assert (
        bayes_optimal_risk(coarse, prior, losses)
        == min(exhaustive_rule_risks(coarse, prior, losses))
        == F(1, 4)
    )


def test_invalid_or_parameter_dependent_channel_cannot_be_assumed() -> None:
    fine = ((F(1), F(0)), (F(1), F(0)))
    with pytest.raises(ValueError, match="sum to one"):
        garble(fine, ((F(1, 2), F(1, 4)), (F(0), F(1))))
    assert garble(fine, ((F(1), F(0)), (F(0), F(1)))) != ((F(1), F(0)), (F(0), F(1)))


def test_distinct_experiments_can_be_incomparable_for_distinct_losses() -> None:
    # A observes the first bit and B the second; each is better for its own target.
    a = ((F(1), F(0)), (F(1), F(0)), (F(0), F(1)), (F(0), F(1)))
    b = ((F(1), F(0)), (F(0), F(1)), (F(1), F(0)), (F(0), F(1)))
    prior = (F(1, 4),) * 4
    first = ((F(0), F(1)), (F(0), F(1)), (F(1), F(0)), (F(1), F(0)))
    second = ((F(0), F(1)), (F(1), F(0)), (F(0), F(1)), (F(1), F(0)))
    assert (
        bayes_optimal_risk(a, prior, first) == 0 < bayes_optimal_risk(b, prior, first)
    )
    assert (
        bayes_optimal_risk(b, prior, second) == 0 < bayes_optimal_risk(a, prior, second)
    )


def test_grouping_can_strictly_increase_bayes_risk() -> None:
    fine = ((F(1), F(0), F(0)), (F(0), F(1, 2), F(1, 2)))
    grouping = ((F(1), F(0)), (F(1), F(0)), (F(0), F(1)))
    prior = (F(1, 2), F(1, 2))
    losses = ((F(0), F(1)), (F(1), F(0)))
    assert bayes_optimal_risk(fine, prior, losses) == 0
    assert bayes_optimal_risk(garble(fine, grouping), prior, losses) == F(1, 4)


def test_rule_enumeration_refuses_oversized_space_before_materialization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.analysis.lra.observation import experiments

    monkeypatch.setattr(experiments, "MAX_EXHAUSTIVE_RULES", 4)
    prior = (F(1),)
    loss = ((F(0), F(1)),)
    assert len(exhaustive_rule_risks(((F(1, 2), F(1, 2)),), prior, loss)) == 4
    with pytest.raises(ValueError, match="exceeds the supported bound"):
        exhaustive_rule_risks(((F(1, 3), F(1, 3), F(1, 3)),), prior, loss)
