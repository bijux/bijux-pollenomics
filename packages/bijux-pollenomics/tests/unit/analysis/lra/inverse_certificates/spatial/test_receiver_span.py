from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spatial.receiver_span import (
    dot,
    projection_residual,
    squared_worst_error,
)


def test_redundant_nonorthogonal_receivers_leave_zero_response_direction() -> None:
    a = (Q(1, 3),) * 3
    receivers = ((Q(1), Q(1), Q(0)), (Q(2), Q(2), Q(0)))
    residual = projection_residual(a, receivers)
    assert residual == (Q(0), Q(0), Q(1, 3))
    assert [dot(residual, k) for k in receivers] == [0, 0]
    assert squared_worst_error(a, receivers, Q(1)) == Q(1, 9)
    assert Q(1, 2) * residual[2] == Q(1, 6)


def test_inside_span_nonorthogonal_and_zero_radius() -> None:
    a = (Q(1), Q(2), Q(0))
    receivers = ((Q(1), Q(1), Q(0)), (Q(0), Q(1), Q(0)))
    assert projection_residual(a, receivers) == (Q(0),) * 3
    assert squared_worst_error((Q(0), Q(0), Q(1)), receivers, Q(0)) == 0
    assert projection_residual((Q(1),), ((Q(0),),)) == (Q(1),)


def test_incompatible_shapes_and_radius_are_refused() -> None:
    with pytest.raises(ValueError):
        projection_residual((Q(1),), ())
    with pytest.raises(ValueError):
        projection_residual((Q(1),), ((Q(1), Q(1)),))
    with pytest.raises(ValueError):
        squared_worst_error((Q(1),), ((Q(1),),), Q(-1))
