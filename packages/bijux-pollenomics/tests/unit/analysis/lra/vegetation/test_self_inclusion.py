from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.vegetation.self_inclusion import (
    binary_residual_losses,
)


def test_exact_enumeration_matches_iid_influence_formula():
    for n in (2, 3, 5):
        assert binary_residual_losses(n) == (
            Q(n - 1, 4 * n),
            Q(n, 4 * (n - 1)),
            Q(1, 4 * n),
            Q(0),
        )


def test_unavailable_or_unbounded_design_is_refused():
    for n in (0, 1, 13, True):
        with pytest.raises(ValueError):
            binary_residual_losses(n)
