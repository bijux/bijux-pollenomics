"""Finite moment realization witnesses and exact separation."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.essd_reproduction.pft_covariance.finite_moment_support import (
    MomentContext,
    bound_separating_certificate,
    is_separating_certificate,
    is_witness,
    validate_moments,
)

HALF = (F(1, 2), F(1, 2))
QUARTERS = ((F(1, 4), F(1, 4)), (F(1, 4), F(1, 4)))
VERTICES = ((F(1), F(0)), (F(0), F(1)))


def test_midpoint_moments_not_realizable_by_vertices_but_realizable_with_midpoint() -> (
    None
):
    validate_moments(HALF, QUARTERS)
    # Feature axis: 1, means 0 and 1, then M00,M01,M10,M11.
    # The dual -M01 vanishes at each vertex and is negative at the target.
    dual = (F(0), F(0), F(0), F(0), F(-1), F(0), F(0))
    assert is_separating_certificate(VERTICES, HALF, QUARTERS, dual)
    assert not is_separating_certificate(VERTICES + (HALF,), HALF, QUARTERS, dual)
    assert is_witness(VERTICES + (HALF,), HALF, QUARTERS, (F(0), F(0), F(1)))
    assert not is_witness(VERTICES, HALF, QUARTERS, (F(1, 2), F(1, 2)))


def test_valid_finite_draw_population() -> None:
    means = HALF
    moments = ((F(1, 2), F(0)), (F(0), F(1, 2)))
    assert is_witness(VERTICES, means, moments, (F(1, 2), F(1, 2)))


def test_invalid_inputs_and_missing_support() -> None:
    with pytest.raises(ValueError, match="symmetric"):
        validate_moments(HALF, ((F(1, 4), F(1, 4)), (F(0), F(1, 2))))
    with pytest.raises(ValueError, match="positive semidefinite"):
        validate_moments(HALF, ((F(1, 8), F(3, 8)), (F(3, 8), F(1, 8))))
    with pytest.raises(ValueError, match="close"):
        validate_moments(HALF, ((F(1, 2), F(0)), (F(0), F(1, 4))))
    with pytest.raises(ValueError, match="nonempty"):
        is_witness((), HALF, QUARTERS, ())
    with pytest.raises(ValueError):
        is_witness(VERTICES, HALF, QUARTERS, (F(-1), F(2)))
    with pytest.raises(ValueError):
        is_separating_certificate(VERTICES, HALF, QUARTERS, (F(1),))
    with pytest.raises(ValueError, match="cross moments"):
        validate_moments(HALF, None)
    with pytest.raises(ValueError, match="simplex grid"):
        is_separating_certificate(
            iter(VERTICES),  # type: ignore[arg-type]
            HALF,
            QUARTERS,
            (F(0), F(0), F(0), F(0), F(-1), F(0), F(0)),
        )


def test_certificate_is_bound_to_declared_source_and_ordered_axes() -> None:
    context = MomentContext(
        "two-category-rational-support",
        ("cereal", "remaining cover"),
        "dimensionless fraction",
        "population raw second moment E[XX^T]",
    )
    dual = (F(0), F(0), F(0), F(0), F(-1), F(0), F(0))
    assert bound_separating_certificate(
        context, context, VERTICES, HALF, QUARTERS, dual
    )
    for other in (
        MomentContext(
            "another edition", context.taxa, context.unit, context.definition
        ),
        MomentContext(
            context.source_edition,
            tuple(reversed(context.taxa)),
            context.unit,
            context.definition,
        ),
    ):
        with pytest.raises(ValueError, match="expected source context"):
            bound_separating_certificate(context, other, VERTICES, HALF, QUARTERS, dual)
    for invalid in (
        MomentContext("", context.taxa, context.unit, context.definition),
        MomentContext(
            context.source_edition,
            ("cereal", "cereal"),
            context.unit,
            context.definition,
        ),
        MomentContext(context.source_edition, context.taxa, "%", context.definition),
        MomentContext(context.source_edition, context.taxa, context.unit, "covariance"),
    ):
        with pytest.raises(ValueError, match="invalid source"):
            bound_separating_certificate(
                invalid, context, VERTICES, HALF, QUARTERS, dual
            )
