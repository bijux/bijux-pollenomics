"""The represented common-support diagnostic retains sample ownership."""

from dataclasses import replace
from itertools import product

import pytest

from bijux_pollenomics.adna.domain.models import AdnaLocalitySummary
from bijux_pollenomics.adna.domain.models.localities import AdnaSampleChronologySupport
from bijux_pollenomics.analysis.propagation.candidates.common_support import (
    common_chronology_support,
)
from bijux_pollenomics.analysis.propagation.candidates.scoring import _windows_overlap

from .support import locality


def _row(name: str, intervals: list[tuple[int, int]]) -> AdnaLocalitySummary:
    original = locality(1, species_latin_name=name)
    samples = tuple(f"{name}-{i}" for i in range(len(intervals)))
    return replace(
        original,
        sample_count=len(samples),
        sample_ids=samples,
        sample_chronologies=tuple(
            AdnaSampleChronologySupport(
                sample_id=sample,
                chronology=replace(
                    original.chronology, time_start_bp=lo, time_end_bp=hi
                ),
            )
            for sample, (lo, hi) in zip(samples, intervals, strict=True)
        ),
    )


def test_pairwise_support_does_not_imply_common_support() -> None:
    rows = [
        _row("A", [(100, 100), (300, 300)]),
        _row("B", [(100, 100), (200, 200)]),
        _row("C", [(200, 200), (300, 300)]),
    ]
    result = common_chronology_support(rows)
    assert all(
        _windows_overlap(a, b)
        for a, b in ((rows[0], rows[1]), (rows[0], rows[2]), (rows[1], rows[2]))
    )
    assert all(pair[2] for pair in result.pairwise)
    assert result.common == ()
    assert result == common_chronology_support(list(reversed(rows)))


def test_closed_endpoints_ownership_and_unresolved() -> None:
    rows = [_row("A", [(1, 3)]), _row("B", [(3, 5)])]
    result = common_chronology_support(rows)
    assert result.common == ((3, 3),)
    assert {row.sample_id for row in result.supports} == {"A-0", "B-0"}
    changed = replace(rows[1], sample_namespace="changed")
    assert common_chronology_support([rows[0], changed]).supports != result.supports
    missing = common_chronology_support([rows[0], _row("B", [])])
    assert missing.common is None and missing.unsupported_species == ("B",)
    assert missing.pairwise[0][2] is None
    with pytest.raises(ValueError, match="unique"):
        common_chronology_support([*rows, rows[0]])


def test_small_unions_match_independent_membership() -> None:
    intervals = [(lo, hi) for lo in range(3) for hi in range(lo, 3)]
    for first, second, third in product(intervals, repeat=3):
        rows = [_row("A", [first]), _row("B", [second]), _row("C", [third])]
        result = common_chronology_support(rows)
        assert result.common is not None
        for point in range(3):
            assert any(lo <= point <= hi for lo, hi in result.common) == all(
                lo <= point <= hi for lo, hi in (first, second, third)
            )
