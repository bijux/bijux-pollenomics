"""Exact controls for a synthetic two-compartment, two-tracer design."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.lead210.paired_transport import (
    Transport,
    sensitivity_determinant,
)


def test_deep_and_surface_activities_satisfy_both_compartment_balances() -> None:
    transport, decay, source = Transport(F(1), F(1)), F(2), F(3)
    r, b = transport.accumulation, transport.mixing_exchange
    deep = source / transport.inverse_response(decay)
    surface = deep * (r + b + decay) / (r + b)
    assert source - (r + b + decay) * surface + b * deep == 0
    assert (r + b) * surface - (r + b + decay) * deep == 0
    assert surface > 0 and deep > 0


def test_equal_decay_profiles_coincide_and_distinct_responses_separate() -> None:
    first, second = Transport(F(1), F(1)), Transport(F(1, 2), F(1, 2))
    assert first.inverse_response(F(1)) == second.inverse_response(F(1)) == F(7, 2)
    assert first.inverse_response(F(2)) == 7
    assert second.inverse_response(F(2)) == F(17, 2)
    assert sensitivity_determinant(first, (F(1), F(1))) == 0
    assert sensitivity_determinant(first, (F(1), F(2))) == F(-3, 4)


def test_rank_follows_exact_analytic_jacobian() -> None:
    transport = Transport(F(2), F(3))
    first, second = F(1, 5), F(4, 5)
    q = transport.accumulation + transport.mixing_exchange
    first_a, second_a = first**2 / q**2, second**2 / q**2
    direct = (1 - first_a) * (-second_a) - (1 - second_a) * (-first_a)
    assert sensitivity_determinant(transport, (first, second)) == direct
    assert sensitivity_determinant(transport, (second, first)) == -direct


def test_unknown_sources_allow_distinct_rates_for_same_deep_observations() -> None:
    first, second = Transport(F(1), F(1)), Transport(F(1, 2), F(1, 2))
    for decay in (F(1), F(2)):
        observed_deep = F(1) / first.inverse_response(decay)
        alternate_source = observed_deep * second.inverse_response(decay)
        assert alternate_source > 0
        assert alternate_source / second.inverse_response(decay) == observed_deep


def test_unknown_sources_allow_identical_complete_two_compartment_profiles() -> None:
    first, second = Transport(F(1), F(1)), Transport(F(1, 2), F(3, 2))
    for decay in (F(1), F(2)):
        surface = F(1)
        deep = F(2) / (2 + decay)
        sources = []
        for transport in (first, second):
            r, b = transport.accumulation, transport.mixing_exchange
            source = (r + b + decay) * surface - b * deep
            assert source > 0
            assert source - (r + b + decay) * surface + b * deep == 0
            assert (r + b) * surface - (r + b + decay) * deep == 0
            assert source / deep == transport.inverse_response(decay)
            sources.append(source)
        assert sources[0] != sources[1]


def test_different_exchange_by_tracer_can_mimic_common_transport() -> None:
    shared = Transport(F(1), F(1))
    for decay, alternative_exchange in ((F(1), F(1, 2)), (F(2), F(11, 10))):
        alternative = Transport(F(1, 2), alternative_exchange)
        assert alternative.inverse_response(decay) == shared.inverse_response(decay)


@pytest.mark.parametrize("rate,exchange", [(F(0), F(1)), (F(1), F(-1))])
def test_unphysical_transport_is_refused(rate: F, exchange: F) -> None:
    with pytest.raises(ValueError):
        Transport(rate, exchange)


def test_missing_or_nonpositive_tracer_cannot_establish_rank() -> None:
    with pytest.raises(ValueError):
        sensitivity_determinant(Transport(F(1), F(0)), (F(1), F(0)))
    with pytest.raises(ValueError, match="two decay constants"):
        sensitivity_determinant(Transport(F(1), F(0)), (F(1),))  # type: ignore[arg-type]
