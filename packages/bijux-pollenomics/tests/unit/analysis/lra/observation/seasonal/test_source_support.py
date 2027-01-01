"""Seasonal source ambiguity and separately modeled crop emission."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.seasonal.source_support import (
    SeasonalHistory,
    cereal_emission,
    compatible,
    contributions,
)


def test_annual_equivalence_and_seasonal_separation() -> None:
    flowering = ((Q(1), Q(1)), (Q(1), Q(1)))
    transport = ((Q(1), Q(1)), (Q(2), Q(1)))
    a = SeasonalHistory("early", ((Q(1), Q(0)), (Q(0), Q(0))), flowering, transport)
    b = SeasonalHistory("late", ((Q(0), Q(0)), (Q(1, 2), Q(0))), flowering, transport)
    c = SeasonalHistory(
        "other-source", ((Q(0), Q(1)), (Q(0), Q(0))), flowering, transport
    )
    assert contributions(a) == contributions(b) == ((Q(1), Q(0)), Q(1))
    assert compatible((a, b), Q(1), 0) == (Q(1, 4), Q(1, 2), ("late",), ("early",))
    assert compatible((a, c), Q(1), 0, target="deposition") == (
        Q(0),
        Q(1),
        ("other-source",),
        ("early",),
    )
    assert compatible((a, c), Q(1), 0, (Q(1), Q(0)), target="deposition") == (
        Q(0),
        Q(1),
        ("other-source",),
        ("early",),
    )
    assert compatible((a, b), Q(1), 0, (Q(1), Q(0))) == (
        Q(1, 2),
        Q(1, 2),
        ("early",),
        ("early",),
    )
    assert compatible((a, b), Q(2), 0) is None
    with pytest.raises(ValueError):
        compatible((a, a), Q(1), 0)


def test_crop_emission_factorization_and_zero_cases() -> None:
    mixture = ((Q(1, 2), Q(1, 4)), (Q(1, 2), Q(3, 4)))
    assert (
        cereal_emission(
            Q(4), Q(2), Q(1, 2), Q(1), mixture, removed_before_flowering=False
        )
        == 2
    )
    perennial = SeasonalHistory(
        "perennial",
        ((Q(1, 2), Q(0)), (Q(1, 2), Q(0))),
        ((Q(1), Q(0)), (Q(1), Q(0))),
        ((Q(1), Q(1)), (Q(1), Q(1))),
    )
    assert contributions(perennial) == ((Q(1), Q(0)), Q(1))
    assert (
        cereal_emission(
            Q(4), Q(2), Q(1, 2), Q(1), mixture, removed_before_flowering=True
        )
        == 0
    )
    assert (
        cereal_emission(
            Q(0), Q(2), Q(1, 2), Q(1), mixture, removed_before_flowering=False
        )
        == 0
    )
    with pytest.raises(ValueError):
        cereal_emission(
            Q(4), Q(2), Q(1), Q(1), ((Q(1, 2), Q(1)),), removed_before_flowering=False
        )


def test_flowering_cover_compensation_and_zero_response() -> None:
    one = ((Q(1), Q(1)), (Q(1), Q(1)))
    sparse = SeasonalHistory(
        "sparse", ((Q(1, 2), Q(0)), (Q(0), Q(0))), ((Q(2), Q(1)), (Q(1), Q(1))), one
    )
    dense = SeasonalHistory("dense", ((Q(1), Q(0)), (Q(0), Q(0))), one, one)
    assert contributions(sparse)[1] == contributions(dense)[1] == 1
    assert compatible((sparse, dense), Q(1), 0) == (
        Q(1, 4),
        Q(1, 2),
        ("sparse",),
        ("dense",),
    )
    zero = ((Q(0), Q(0)), (Q(0), Q(0)))
    unobserved = SeasonalHistory(
        "zero-flowering", ((Q(1), Q(0)), (Q(0), Q(0))), zero, one
    )
    assert contributions(unobserved)[1] == 0
    with pytest.raises(ValueError):
        compatible(iter((sparse, dense)), Q(1), 0)  # type: ignore[arg-type]
