"""Check the literal two-taxon cross-bin gap and its attaining witnesses."""

from dataclasses import replace
from fractions import Fraction as F
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.literal_pair_trajectory.lake_gap import (
    SharedBin,
    gap_envelope,
    replay,
    verify_minimum,
)

ROOT = Path(__file__).resolve().parents[5]


def test_shared_gap_extrema_and_refusals() -> None:
    bins = (
        SharedBin(1, (F(1, 10), F(2, 10)), (F(3, 10), F(4, 10))),
        SharedBin(2, (F(5, 10), F(6, 10)), (F(2, 10), F(3, 10))),
    )
    bounds = gap_envelope(bins)
    assert bounds.minimum == F(3, 10)
    assert bounds.maximum == F(7, 10)
    assert tuple(p.difference for p in bounds.minimum_witness) == (F(-1, 10), F(2, 10))
    assert tuple(p.difference for p in bounds.maximum_witness) == (F(-3, 10), F(4, 10))
    with pytest.raises(ValueError, match="distinct"):
        gap_envelope((bins[0], bins[0]))
    with pytest.raises(ValueError, match="exact closed"):
        gap_envelope((replace(bins[0], second=(F(1), F(0))), bins[1]))


def test_retained_lake_intervals_require_positive_cross_bin_range() -> None:
    result = replay(ROOT)
    assert len(result.minimum_witness) == 11
    assert F("0.05528880") < result.minimum < F("0.05528881")
    assert F("0.83973291") < result.maximum < F("0.83973292")
    for witness, width in (
        (result.minimum_witness, result.minimum),
        (result.maximum_witness, result.maximum),
    ):
        gaps = [row.difference for row in witness]
        assert max(gaps) - min(gaps) == width


def test_compiled_shared_gap_on_retained_lake_intervals() -> None:
    configured = os.getenv("BIJUX_LRA_SHARED_LAKE_GAP_CHECKER")
    if not configured:
        pytest.skip("compiled shared lake-gap checker not selected")
    checker = Path(configured)
    assert replay(ROOT, checker=checker) == replay(ROOT)
    bins = (
        SharedBin(1, (F(1, 10), F(2, 10)), (F(3, 10), F(4, 10))),
        SharedBin(2, (F(5, 10), F(6, 10)), (F(2, 10), F(3, 10))),
    )
    result = gap_envelope(bins)
    damaged = replace(result.minimum_witness[0], first=F(9, 10))
    with pytest.raises(ValueError, match="checker refused"):
        verify_minimum(
            bins,
            replace(result, minimum_witness=(damaged, result.minimum_witness[1])),
            checker,
        )
