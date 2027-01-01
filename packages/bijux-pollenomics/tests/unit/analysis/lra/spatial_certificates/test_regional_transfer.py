"""Check conservation and the surplus lower certificate."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.regional_transfer import (
    minimum_transfer,
    transfer_with_removal,
)


def test_growing_and_shrinking_regions_have_a_minimum_flow() -> None:
    before, after = (F(3), F(1), F(2)), (F(1), F(4), F(1))
    amount, rows = minimum_transfer(before, after)
    assert amount == 3
    reconstructed = list(before)
    for source, target, flow in rows:
        reconstructed[source] -= flow
        reconstructed[target] += flow
    assert tuple(reconstructed) == after
    assert amount == sum(max(b - a, F(0)) for b, a in zip(before, after, strict=True))


def test_unequal_totals_require_an_explicit_source_or_sink() -> None:
    with pytest.raises(ValueError, match="equal national totals"):
        minimum_transfer((F(2), F(1)), (F(1), F(1)))
    assert minimum_transfer((F(0), F(1)), (F(0), F(1))) == (0, ())


def test_decline_can_include_transfer_and_explicit_removal() -> None:
    moved, removed, flows = transfer_with_removal((F(4), F(1)), (F(1), F(3)))
    assert (moved, removed) == (2, 1)
    assert flows == ((0, 1, F(2)), (0, 2, F(1)))
    with pytest.raises(ValueError, match="creation source"):
        transfer_with_removal((F(1),), (F(2),))
