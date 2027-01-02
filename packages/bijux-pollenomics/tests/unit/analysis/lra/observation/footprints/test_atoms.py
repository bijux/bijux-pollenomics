from dataclasses import replace
from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.footprints.atoms import (
    ReceiverKernel,
    ReceiverSupport,
    coverage,
    kernel_overlap,
    supported_kernel_overlap,
)


def test_disjoint_duplicate_partial_and_triple_coverage():
    areas = (Q(1), Q(1), Q(1))
    a = (True, True, False)
    b = (False, True, True)
    assert (
        coverage(areas, (a, b)).union,
        coverage(areas, (a, b)).summed,
        coverage(areas, (a, b)).repeated,
    ) == (3, 4, 1)
    assert (coverage(areas, (a, a)).union, coverage(areas, (a, a)).repeated) == (2, 2)
    assert coverage(areas, ((True, False, False), (False, False, True))).repeated == 0
    assert (coverage(areas, (a, b, a)).union, coverage(areas, (a, b, a)).repeated) == (
        3,
        3,
    )


def test_kernel_overlap_changes_with_fixed_geography():
    areas = (Q(1), Q(1), Q(1))
    assert kernel_overlap(
        areas, (Q(1, 2), Q(1, 2), Q(0)), (Q(0), Q(1, 2), Q(1, 2))
    ) == Q(1, 2)
    assert kernel_overlap(
        areas, (Q(3, 4), Q(1, 4), Q(0)), (Q(0), Q(1, 4), Q(3, 4))
    ) == Q(1, 4)
    with pytest.raises(ValueError, match="integrate"):
        kernel_overlap(areas, (Q(1), Q(1), Q(0)), (Q(0), Q(1, 2), Q(1, 2)))


def test_missing_kernel_is_refused():
    with pytest.raises(ValueError, match="kernel densities"):
        kernel_overlap((Q(1),), None, (Q(1),))  # type: ignore[arg-type]


def test_kernel_overlap_binds_receiver_support_units_and_period():
    areas = (Q(1), Q(1), Q(1))
    axis = ("left", "middle", "right")
    west = ReceiverSupport(
        "west", "synthetic-mask", "period-a", axis, (True, True, False)
    )
    east = ReceiverSupport(
        "east", "synthetic-mask", "period-a", axis, (False, True, True)
    )
    left = ReceiverKernel(
        "west",
        "synthetic-mask",
        "period-a",
        axis,
        "uniform",
        "km^-2",
        (Q(1, 2), Q(1, 2), Q(0)),
    )
    right = ReceiverKernel(
        "east",
        "synthetic-mask",
        "period-a",
        axis,
        "uniform",
        "km^-2",
        (Q(0), Q(1, 2), Q(1, 2)),
    )
    result = supported_kernel_overlap(areas, axis, west, east, left, right)
    assert result is not None
    assert (result.coefficient, result.atom_ids, result.kernel_versions) == (
        Q(1, 2),
        axis,
        ("uniform", "uniform"),
    )
    assert supported_kernel_overlap(areas, axis, west, east, left, None) is None
    with pytest.raises(ValueError, match="conflicting support"):
        supported_kernel_overlap(
            areas, axis, west, replace(east, receiver="west"), None, None
        )
    duplicate = supported_kernel_overlap(areas, axis, west, west, left, left)
    assert duplicate is not None and duplicate.coefficient == 1
    alternative = replace(left, density=(Q(3, 4), Q(1, 4), Q(0)))
    with pytest.raises(ValueError, match="conflicting densities"):
        supported_kernel_overlap(areas, axis, west, west, left, alternative)
    distinct_version = replace(alternative, version="alternative")
    result = supported_kernel_overlap(areas, axis, west, west, left, distinct_version)
    assert result is not None and result.coefficient == Q(3, 4)
    tail = replace(right, version="tail", density=(Q(0), Q(1, 4), Q(3, 4)))
    short = replace(left, version="short", density=(Q(3, 4), Q(1, 4), Q(0)))
    result = supported_kernel_overlap(areas, axis, west, east, short, tail)
    assert result is not None and result.coefficient == Q(1, 4)
    for bad in (
        replace(left, receiver="east"),
        replace(left, atom_ids=tuple(reversed(axis))),
        replace(left, period="period-b"),
        replace(left, geometry_revision="other"),
        replace(left, version=""),
        replace(left, unit="m^-2"),
        replace(left, density=(Q(0), Q(1, 2), Q(1, 2))),
        replace(left, density=(Q(1), Q(1), Q(0))),
    ):
        with pytest.raises(ValueError):
            supported_kernel_overlap(areas, axis, west, east, bad, right)
    with pytest.raises(ValueError, match="period"):
        supported_kernel_overlap(
            areas, axis, west, replace(east, period="period-b"), left, right
        )

    with pytest.raises(ValueError, match="support identity"):
        supported_kernel_overlap(
            areas,
            axis,
            west,
            replace(east, atom_ids=tuple(reversed(axis))),
            left,
            right,
        )


def test_coverage_refuses_one_pass_or_mutable_support_axes():
    areas = (Q(1), Q(1))
    rows = ((True, False), (False, True))
    assert coverage(areas, rows).union == 2
    with pytest.raises(ValueError, match="supports"):
        coverage(areas, iter(rows))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="supports"):
        coverage(areas, ([True, False], [False, True]))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="atom areas"):
        coverage(iter(areas), rows)  # type: ignore[arg-type]
