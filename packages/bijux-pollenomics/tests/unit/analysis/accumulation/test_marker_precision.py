from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.accumulation.marker_precision import (
    concentration_bounds,
    confidence_set,
    mass,
    ratio_moments,
    relative_threshold,
    shared_covariance,
)


def test_conditional_ratio_and_batch_covariance() -> None:
    assert ratio_moments(2, Q(1, 2)) == (Q(1, 4), Q(2, 3), Q(2, 9))
    assert shared_covariance(Q(2, 3), Q(2, 9), Q(2), Q(1)) == Q(4, 9)
    assert shared_covariance(Q(2, 3), Q(2, 9), Q(2), Q(1), shared_counts=True) == Q(
        14, 9
    )
    with pytest.raises(ValueError):
        ratio_moments(2, Q(0))
    with pytest.raises(ValueError):
        shared_covariance(Q(0), Q(1), Q(2), Q(1))
    with pytest.raises(ValueError):
        shared_covariance(Q(1), Q(1), Q(0), Q(1))


def test_fixed_sample_coverage_and_marker_threshold() -> None:
    grid = (Q(1, 4), Q(1, 2), Q(3, 4))
    for p in grid:
        coverage = sum(
            (
                mass(4, k, p)
                for k in range(5)
                if p in confidence_set(4, k, grid, Q(1, 4))
            ),
            Q(),
        )
        assert coverage >= Q(3, 4)
    assert confidence_set(4, 0, grid, Q(1, 4)) == (Q(1, 4),)
    assert relative_threshold(4, grid, Q(1, 4), Q(1, 10)) == 4
    assert relative_threshold(4, (Q(3, 4), Q(1)), Q(1, 4), Q(1, 10)) is None
    for n, candidates, level in ((0, grid, Q(1, 4)), (4, (), Q(1, 4)), (4, grid, Q(0))):
        with pytest.raises(ValueError):
            relative_threshold(n, candidates, level, Q(1, 10))
    with pytest.raises(ValueError, match="optional stopping"):
        confidence_set(4, 2, grid, Q(1, 4), fixed_sample=False)


def test_bounds_refuse_absent_marker_and_incompatible_units() -> None:
    assert concentration_bounds(
        3, 2, (Q(10), Q(12)), (Q(2), Q(3)), unit="count/volume"
    ) == (Q(5), Q(9))
    with pytest.raises(ValueError, match="marker"):
        concentration_bounds(3, 0, (Q(10), Q(12)), (Q(2), Q(3)), unit="count/volume")
    with pytest.raises(ValueError, match="units"):
        concentration_bounds(3, 2, (Q(10), Q(12)), (Q(2), Q(3)), unit="count/mass")


def test_retained_table_and_figure_show_exact_conditional_distribution() -> None:
    import csv
    from pathlib import Path
    from xml.etree import ElementTree

    from bijux_pollenomics.analysis.accumulation import marker_precision

    root = Path(marker_precision.__file__).parent
    with (root / "marker-precision.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        k = int(row["marker_count"])
        assert Q(row["conditional_probability"]) == mass(2, k, Q(1, 2)) / (
            1 - mass(2, 0, Q(1, 2))
        )
        assert Q(row["ratio"]) == Q(2 - k, k)
    tree = ElementTree.parse(root / "marker-precision.svg")
    rects = tree.findall("{http://www.w3.org/2000/svg}rect")
    assert [int(rect.get("width", "0")) for rect in rects[1:]] == [100, 200]
    assert [Q(row["conditional_probability"]) for row in reversed(rows)] == [
        Q(1, 3),
        Q(2, 3),
    ]
