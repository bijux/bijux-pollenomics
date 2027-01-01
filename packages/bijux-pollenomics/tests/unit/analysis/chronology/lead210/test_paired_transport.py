"""Independent exact controls for a synthetic two-tracer design."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.lead210.paired_transport import (
    Transport,
    sensitivity_determinant,
)


def test_equal_decay_profiles_are_identical_but_distinct_decays_separate() -> None:
    first = Transport(F(1), F(1))
    second = Transport(F(1, 2), F(0))
    for mass in (F(1, 10), F(1), F(20)):
        assert first.log_ratio(mass, F(1)) == second.log_ratio(mass, F(1))
        assert first.log_ratio(mass, F(2)) != second.log_ratio(mass, F(2))
        assert sensitivity_determinant(first, mass, (F(1), F(1))) == 0
        assert sensitivity_determinant(first, mass, (F(1), F(2))) == mass**2


def test_rank_and_loss_sign_follow_the_exact_analytic_jacobian() -> None:
    transport = Transport(F(2), F(3))
    mass, first, second = F(3, 2), F(1, 5), F(4, 5)
    derivative_rate_1 = mass * first / transport.accumulation**2
    derivative_rate_2 = mass * second / transport.accumulation**2
    derivative_loss = -mass
    direct = derivative_rate_1 * derivative_loss - derivative_rate_2 * derivative_loss
    assert sensitivity_determinant(transport, mass, (first, second)) == direct
    assert sensitivity_determinant(transport, mass, (second, first)) == -direct


def test_unknown_boundary_activities_admit_distinct_transport_at_one_depth() -> None:
    first, second = Transport(F(1), F(1)), Transport(F(1, 2), F(0))
    mass = F(1)
    for decay in (F(1), F(2)):
        observed_log = first.log_ratio(mass, decay)
        alternate_log_boundary = observed_log - second.log_ratio(mass, decay)
        assert alternate_log_boundary + second.log_ratio(mass, decay) == observed_log


def test_distinct_tracer_losses_can_reproduce_common_loss_slopes() -> None:
    shared = Transport(F(1), F(1))
    for decay, alternative_loss in ((F(1), F(3, 2)), (F(2), F(2))):
        alternative = Transport(F(2), alternative_loss)
        assert alternative.log_ratio(F(1), decay) == shared.log_ratio(F(1), decay)


@pytest.mark.parametrize("rate,loss", [(F(0), F(1)), (F(1), F(-1))])
def test_unphysical_transport_is_refused(rate: F, loss: F) -> None:
    with pytest.raises(ValueError):
        Transport(rate, loss)


@pytest.mark.parametrize("mass,decay", [(F(0), F(1)), (F(1), F(0))])
def test_missing_mass_or_tracer_cannot_establish_rank(mass: F, decay: F) -> None:
    with pytest.raises(ValueError):
        sensitivity_determinant(Transport(F(1), F(0)), mass, (F(1), decay))
