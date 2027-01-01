"""Independent exact checks for binary transport primal and dual bounds."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.binary_coupling import (
    coupling_bounds,
    difference_variance_bounds,
    threshold_event,
    weighted_bounds,
)


def test_primal_dual_certificates_for_every_binary_event() -> None:
    for p, q in ((F(1, 2), F(1, 2)), (F(1, 3), F(3, 4)), (F(0), F(1)), (F(1), F(1))):
        for mask in range(16):
            event = tuple(bool(mask & (1 << index)) for index in range(4))
            lower, upper = coupling_bounds(p, q, event)
            for result, direction in ((lower, -1), (upper, 1)):
                a, b, c, d = result.joint
                assert min(result.joint) >= 0 and sum(result.joint) == 1
                assert c + d == p and b + d == q
                r0, r1, c0, c1 = result.dual
                dual = r0 * (1 - p) + r1 * p + c0 * (1 - q) + c1 * q
                assert (
                    dual
                    == result.value
                    == sum(
                        (F(e) * v for e, v in zip(event, result.joint, strict=True)),
                        F(0),
                    )
                )
                for bound, value in zip(
                    (r0 + c0, r0 + c1, r1 + c0, r1 + c1), event, strict=True
                ):
                    assert direction * (bound - int(value)) >= 0


def test_independent_aligned_and_opposite_joint_laws() -> None:
    lower, upper = coupling_bounds(F(1, 2), F(1, 2), (False, False, False, True))
    assert (lower.value, upper.value) == (F(0), F(1, 2))
    assert lower.joint == (F(0), F(1, 2), F(1, 2), F(0))
    assert upper.joint == (F(1, 2), F(0), F(0), F(1, 2))
    independent = (F(1, 4),) * 4
    assert independent[3] == F(1, 4)
    assert threshold_event((F(0), F(1)), (F(0), F(1)), F(1), strict=True) == (
        False,
        False,
        False,
        True,
    )
    assert threshold_event((F(0), F(1)), (F(0), F(1)), F(1), strict=False) == (
        False,
        True,
        True,
        True,
    )
    with pytest.raises(ValueError):
        coupling_bounds(F(2), F(1, 2), (False, False, False, True))


def test_fixed_model_weights_keep_conditional_witnesses() -> None:
    event = (False, False, False, True)
    result = weighted_bounds(
        ((F(1, 2), F(1, 2), F(1, 2), event), (F(1, 2), F(1), F(1), event))
    )
    assert result[:2] == (F(1, 2), F(3, 4))
    assert tuple(bound.value for bound in result[2]) == (F(0), F(1))
    assert tuple(bound.value for bound in result[3]) == (F(1, 2), F(1))
    with pytest.raises(ValueError, match="model weights"):
        weighted_bounds(((F(1, 2), F(1), F(1), event),))


def test_shared_couplings_bound_contrast_variance_with_witnesses() -> None:
    result = difference_variance_bounds(F(1, 2), F(1, 2))
    assert (result.minimum, result.independent, result.maximum) == (F(0), F(1, 2), F(1))
    assert result.minimum_joint == (F(1, 2), F(0), F(0), F(1, 2))
    assert result.maximum_joint == (F(0), F(1, 2), F(1, 2), F(0))
    assert result.independent_joint == (F(1, 4),) * 4
    unequal = difference_variance_bounds(F(1, 4), F(3, 4))
    assert (unequal.minimum, unequal.independent, unequal.maximum) == (
        F(1, 4),
        F(3, 8),
        F(3, 4),
    )
    for joint, target in (
        (unequal.minimum_joint, unequal.minimum),
        (unequal.maximum_joint, unequal.maximum),
        (unequal.independent_joint, unequal.independent),
    ):
        a, b, c, d = joint
        assert c + d == F(1, 4) and b + d == F(3, 4)
        mean = c - b
        assert b + c - mean**2 == target
    with pytest.raises(ValueError):
        difference_variance_bounds(F(3, 2), F(1, 2))
