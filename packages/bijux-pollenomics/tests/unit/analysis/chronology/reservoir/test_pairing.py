from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.reservoir.pairing import (
    difference_variance,
    feasible_ages,
    relative_offset,
)


def test_nonlinear_zero_error_confounds_age_and_reservoir():
    assert feasible_ages((F(1), F(2)), (F(0), F(3)), F(4), F(0)) == (
        (F(1), F(3)),
        (F(2), F(0)),
    )
    assert feasible_ages((F(1), F(2)), (F(0), F(3)), F(5), F(0)) == ()
    assert feasible_ages((F(1),), (F(3),), F(4), F(0)) == ((F(1), F(3)),)


def test_paired_error_covariance_and_noncontemporaneous_bias():
    assert difference_variance(F(4), F(9), F(3)) == 7
    assert difference_variance(F(4), F(9), F(0)) == 13
    with pytest.raises(ValueError):
        difference_variance(F(1), F(1), F(2))
    # Shared calibration cancels only for contemporaneous samples.
    assert (F(2) ** 2 + F(3)) - F(1) ** 2 == 6
    assert (F(2) ** 2 + F(3)) - F(2) ** 2 == 3


def test_material_network_and_unpaired_class():
    edges = (("wood", "fish", F(3)), ("fish", "shell", F(2)))
    assert relative_offset(edges, "wood", "shell") == 5
    assert relative_offset(edges, "shell", "wood") == -5
    assert relative_offset(edges, "wood", "unpaired") is None
    with pytest.raises(ValueError, match="conflicting"):
        relative_offset(edges + (("wood", "shell", F(4)),), "wood", "shell")


def test_uncertain_contemporaneity_retains_distinct_joint_histories():
    from bijux_pollenomics.analysis.chronology.reservoir.pairing import (
        PairHypothesis,
        admissible_pairings,
    )

    family = (
        PairHypothesis("paired", F(1), F(1), F(3)),
        PairHypothesis("different-age", F(1), F(2), F(0)),
        PairHypothesis("incompatible", F(1), F(2), F(3)),
    )
    assert admissible_pairings(family, F(1), F(4), F(0)) == (
        ("paired", True, F(3)),
        ("different-age", False, F(0)),
    )
    assert admissible_pairings(family, F(1), F(8), F(0)) == ()
    with pytest.raises(ValueError):
        admissible_pairings((family[0], family[0]), F(1), F(4), F(0))


def test_one_shot_support_cannot_silently_appear_empty():
    from bijux_pollenomics.analysis.chronology.reservoir.pairing import (
        PairHypothesis,
        admissible_pairings,
    )

    with pytest.raises(ValueError):
        feasible_ages(iter((F(1),)), (F(3),), F(4), F(0))
    with pytest.raises(ValueError):
        admissible_pairings(
            iter((PairHypothesis("p", F(1), F(1), F(3)),)), F(1), F(4), F(0)
        )
