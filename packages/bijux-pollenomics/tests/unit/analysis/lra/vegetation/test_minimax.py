from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.vegetation.minimax import loss, minimax


def test_exact_global_certificate_and_feasible_worst_kernel():
    cover, optimum = minimax((Q(0), Q(1)))
    assert (cover, optimum) == (Q(1, 2), Q(1, 4))
    assert loss(cover, Q(0)) == optimum == loss(cover, Q(1))
    assert loss(Q(0), Q(0)) == 0 and loss(Q(0), Q(1)) == 1
    assert minimax((Q(1, 4), Q(3, 4))) == (Q(1, 2), Q(1, 16))
    assert minimax((Q(1, 3), Q(1, 3))) == (Q(1, 3), Q(0))
    for c in (Q(0), Q(1, 4), Q(1, 2), Q(3, 4), Q(1)):
        assert max(loss(c, Q(0)), loss(c, Q(1))) >= optimum


def test_empty_unbounded_or_undefined_domain_is_refused():
    for bounds in ((Q(1), Q(0)), (Q(-1), Q(1)), (Q(0), Q(2))):
        with pytest.raises(ValueError):
            minimax(bounds)
    with pytest.raises(ValueError):
        loss(Q(0), Q(-1))
