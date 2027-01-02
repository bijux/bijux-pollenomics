"""The observation model retains paired settlement and preservation states."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.archaeology.settlement_density import (
    SettlementState,
    density_bounds,
    feasible_densities,
)


def test_equal_observations_retain_different_joint_densities() -> None:
    first = SettlementState("first", "window", F(2), F(1, 2), F(1, 2), F(4), F(1, 2))
    second = SettlementState("second", "window", F(4), F(1, 4), F(1, 2), F(8), F(1, 4))
    assert (first.recorded_intensity, first.recorded_features) == (F(1), F(1))
    assert (second.recorded_intensity, second.recorded_features) == (F(1), F(1))
    admitted = feasible_densities(
        (first, second),
        window="window",
        recorded_intensity=F(1),
        recorded_features=F(1),
    )
    assert density_bounds(admitted) == (F(4), F(16))
    calibrated = feasible_densities(
        (first, second),
        window="window",
        recorded_intensity=F(1),
        recorded_features=F(1),
        visibility=F(1, 2),
        preservation=F(1, 2),
    )
    assert calibrated == (first,)
    assert density_bounds(calibrated) == (F(4), F(4))


def test_zero_visibility_and_temporal_support_are_explicit() -> None:
    zero = SettlementState("zero", "window", F(0), F(0), F(1), F(2), F(1))
    hidden = SettlementState("hidden", "window", F(3), F(0), F(1), F(2), F(1))
    elsewhere = SettlementState("elsewhere", "other", F(9), F(0), F(1), F(2), F(1))
    admitted = feasible_densities(
        (zero, hidden, elsewhere),
        window="window",
        recorded_intensity=F(0),
        recorded_features=F(0),
    )
    assert density_bounds(admitted) == (F(0), F(6))
    with pytest.raises(ValueError, match="common temporal"):
        density_bounds((hidden, elsewhere))
    with pytest.raises(ValueError, match="no joint"):
        feasible_densities(
            (hidden,), window="window", recorded_intensity=F(1), recorded_features=F(0)
        )


def test_invalid_values_and_duplicate_identities_are_refused() -> None:
    with pytest.raises(ValueError, match="exact fractions"):
        SettlementState("bad", "window", F(1), True, F(1), F(1), F(1))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="visibility"):
        SettlementState("bad", "window", F(1), F(2), F(1), F(1), F(1))
    state = SettlementState("same", "window", F(1), F(1), F(1), F(1), F(1))
    with pytest.raises(ValueError, match="identities"):
        feasible_densities(
            (state, state),
            window="window",
            recorded_intensity=F(1),
            recorded_features=F(1),
        )
    with pytest.raises(ValueError, match="nonempty"):
        density_bounds(())


def test_zero_preservation_does_not_identify_size() -> None:
    small = SettlementState("small", "window", F(2), F(1, 2), F(1, 2), F(4), F(0))
    large = SettlementState("large", "window", F(2), F(1, 2), F(1, 2), F(8), F(0))
    admitted = feasible_densities(
        (small, large),
        window="window",
        recorded_intensity=F(1),
        recorded_features=F(0),
        visibility=F(1, 2),
        preservation=F(0),
    )
    assert density_bounds(admitted) == (F(4), F(8))
