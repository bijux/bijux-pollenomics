from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.identifiability.place_pooling import (
    close,
    forward,
    inverse,
    pooled_forward,
)


def test_place_closure_and_common_scale():
    sources = ((Q(1, 4), Q(3, 4)), (Q(3, 4), Q(1, 4)))
    response = (Q(2), Q(1))
    assert inverse(sources[0], response) == (Q(1, 7), Q(6, 7))
    assert inverse(sources[1], response) == (Q(3, 5), Q(2, 5))
    pooled = pooled_forward(sources, response)
    assert pooled == (Q(13, 24), Q(11, 24))
    assert pooled_forward(sources, (Q(10), Q(5))) == pooled
    assert forward(inverse((Q(1), Q(1)), response), response) == (Q(1, 2), Q(1, 2))
    assert pooled_forward(sources, (Q(1), Q(1))) == (Q(1, 2), Q(1, 2))


def test_invalid_support_is_not_silently_normalized():
    with pytest.raises(ValueError):
        close((Q(0), Q(0)))
    with pytest.raises(ValueError):
        inverse((Q(1), Q(0)), (Q(1), Q(0)))
    with pytest.raises(ValueError):
        pooled_forward((), (Q(1), Q(1)))
