from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.productivity_cycles import (
    convert_via_shared,
    cycle_consistent,
)


def test_exact_consistent_and_conflicting_cycles() -> None:
    assert cycle_consistent((Q(2), Q(3), Q(1, 6)), Q(0))
    assert not cycle_consistent((Q(2), Q(3), Q(1, 5)), Q(0))
    assert cycle_consistent((Q(2), Q(3), Q(1, 5)), Q(1, 5))


def test_shared_reference_cancels_only_with_joint_pairing() -> None:
    assert convert_via_shared(Q(2), Q(1), Q(3)) == Q(2, 3)
    assert convert_via_shared(Q(2), Q(10), Q(3)) == Q(2, 3)
    assert (Q(2) / 1) * (Q(10) / 3) == Q(20, 3)


def test_invalid_calibrations_are_refused() -> None:
    with pytest.raises(ValueError):
        convert_via_shared(Q(2), Q(0), Q(3))
    with pytest.raises(ValueError):
        cycle_consistent((Q(2), Q(0)), Q(0))
    with pytest.raises(ValueError):
        cycle_consistent((Q(2),), Q(0))
