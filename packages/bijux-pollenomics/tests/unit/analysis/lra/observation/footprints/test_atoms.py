from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.footprints.atoms import (
    coverage,
    kernel_overlap,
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
