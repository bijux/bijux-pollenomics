"""Test indistinguishable and separated finite disturbance scenarios."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.land_use_constraints.disturbance import (
    Scenario,
    compare_families,
)


@pytest.mark.parametrize("identity", [" ", 2, []])
def test_invalid_scenario_identity_is_refused(identity: object) -> None:
    a = Scenario("a", (F(1),), (F(1),))
    b = Scenario(identity, (F(1),), (F(1),))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="identities"):
        compare_families((a,), (b,), (F(1),), (0,), F(0))


def test_equal_intensity_pulses_and_sustained_input_can_overlap() -> None:
    pulses = Scenario("pulses", (F(1), F(0), F(1), F(0)), (F(1), F(0), F(1), F(0)))
    steady = Scenario("steady", (F(1, 2),) * 4, (F(1, 2),) * 4)
    kernel = (F(1, 2), F(1, 2))
    assert compare_families((pulses,), (steady,), kernel, (1, 2, 3), F(0)).distance == 0
    separated = compare_families((pulses,), (steady,), kernel, (0,), F(0))
    assert separated.distance == F(1, 4)
    assert not separated.error_balls_overlap
    assert compare_families(
        (pulses,), (steady,), kernel, (0,), F(1, 8)
    ).error_balls_overlap
    midpoint = F(3, 8)
    assert abs(midpoint - F(1, 2)) == F(1, 8)
    assert abs(midpoint - F(1, 4)) == F(1, 8)


def test_nuisance_families_are_enumerated_jointly() -> None:
    pulses = Scenario("pulse", (F(1), F(0)), (F(1), F(0)))
    sustained = Scenario("sustained", (F(1, 2), F(1, 2)), (F(1, 2), F(1, 2)))
    adapted = Scenario("adapted", (F(1, 2), F(1, 2)), (F(1), F(0)))
    result = compare_families((pulses,), (sustained, adapted), (F(1),), (0, 1), F(0))
    assert (result.first, result.second, result.distance) == ("pulse", "adapted", F(0))


def test_invalid_or_empty_design_is_refused() -> None:
    a = Scenario("a", (F(1),), (F(1),))
    b = Scenario("b", (F(2),), (F(1),))
    with pytest.raises(ValueError):
        compare_families((), (a,), (F(1),), (0,), F(0))
    with pytest.raises(ValueError, match="equal forcing"):
        compare_families((a,), (b,), (F(1),), (0,), F(0))
    with pytest.raises(ValueError, match="Sample bins"):
        compare_families((a,), (Scenario("b", (F(1),), (F(1),)),), (F(1),), (1,), F(0))
