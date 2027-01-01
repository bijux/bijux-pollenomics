from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.transport.compactness.periodic_kernel import (
    mode_gain,
    truncated_hilbert_schmidt_squared,
)


def test_exact_mode_gains_and_hilbert_schmidt_partial_sums() -> None:
    assert [mode_gain(i) for i in (0, 1, -2, 3)] == [Q(1), Q(1, 2), Q(1, 4), Q(1, 8)]
    assert truncated_hilbert_schmidt_squared(0) == 1
    assert truncated_hilbert_schmidt_squared(1) == Q(3, 2)
    assert truncated_hilbert_schmidt_squared(3) == Q(53, 32)
    assert truncated_hilbert_schmidt_squared(3) < Q(5, 3)


def test_invalid_modes_are_refused() -> None:
    with pytest.raises(ValueError):
        mode_gain(True)
    with pytest.raises(ValueError):
        truncated_hilbert_schmidt_squared(-1)
