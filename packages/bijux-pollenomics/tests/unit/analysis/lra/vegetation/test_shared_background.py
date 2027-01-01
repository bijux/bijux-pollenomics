from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.vegetation.shared_background import (
    Receiver,
    enrichment_bounds,
    shared_interval,
)


def test_common_background_and_sign_sensitive_witnesses():
    a = Receiver("A", Q(1, 4), Q(3, 4))
    b = Receiver("B", Q(2, 5), Q(3, 5))
    common = shared_interval((a, b))
    assert common == (Q(2, 5), Q(3, 5))
    assert enrichment_bounds(Q(1, 2), common) == (-Q(1, 10), Q(1, 10))
    assert enrichment_bounds(Q(1, 2), (Q(2, 5), Q(2, 5))) == (Q(1, 10), Q(1, 10))
    assert shared_interval((a, Receiver("C", Q(4, 5), Q(1)))) is None


def test_missing_or_duplicate_receivers_are_refused():
    with pytest.raises(ValueError):
        shared_interval(())
    with pytest.raises(ValueError):
        shared_interval((Receiver("A", Q(0), Q(1)), Receiver("A", Q(0), Q(1))))
    with pytest.raises(ValueError):
        enrichment_bounds(Q(1, 2), (Q(3, 4), Q(1, 4)))


def test_exact_minimum_background_displacement():
    from bijux_pollenomics.analysis.lra.vegetation.shared_background import (
        minimum_displacement,
    )

    receivers = (Receiver("A", Q(1, 4), Q(3, 4)), Receiver("B", Q(2, 5), Q(3, 5)))
    assert minimum_displacement(Q(1, 2), receivers) == (Q(1, 2), Q(0))
    assert minimum_displacement(Q(1, 5), receivers) == (Q(2, 5), Q(1, 5))
    assert (
        minimum_displacement(Q(1, 2), (receivers[0], Receiver("C", Q(4, 5), Q(1))))
        is None
    )


def test_unknown_receiver_is_not_treated_as_supported():
    with pytest.raises(ValueError):
        shared_interval((None,))  # type: ignore[arg-type]
