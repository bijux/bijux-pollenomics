"""Exact nested-cover support retains fixed eligible-area identity."""

from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.quality_bounds import (
    QualityBounds,
    bound_quality,
    complete_nested_cover,
    summarize_quality,
)

from .support import cell


def vertices(result: QualityBounds) -> list[tuple[F, F]]:
    support = result["joint_support"]
    assert support["unit"] == "percentage_cover"
    return [(F(v["AL"]), F(v["OL"])) for v in support["vertices"]]


def contains(triangle: list[tuple[F, F]], point: tuple[F, F]) -> bool:
    """Independently read the declared triangle's three support inequalities."""
    (base_al, base_ol), (_, top_ol), (top_al, _) = triangle
    al, ol = point
    return (
        base_al <= al <= top_al
        and base_ol <= ol <= top_ol
        and al - base_al <= ol - base_ol
    )


def test_joint_triangle_refuses_invalid_marginal_pair() -> None:
    result = bound_quality([(1.0, True, 40.0, 10.0), (3.0, False, 20.0, 5.0)])
    triangle = vertices(result)
    assert triangle == [(F("2.5"), F(10)), (F("2.5"), F(85)), (F("77.5"), F(85))]
    assert all(contains(triangle, point) for point in triangle)
    assert contains(triangle, (F("6.25"), F(25)))
    assert not contains(
        triangle, (F(55), F(60))
    )  # Both marginal intervals and AL <= OL, but not nested low cover.
    assert result["AL"]["bounds"] == (2.5, 77.5)
    assert result["OL"]["bounds"] == (10.0, 85.0)
    assert json.loads(json.dumps(result))["joint_support"]["vertices"][0] == {
        "AL": "5/2",
        "OL": "10",
    }


def test_revealing_eligible_value_shrinks_support_without_changing_denominator() -> (
    None
):
    rows = [(1.0, True, 40.0, 10.0), (3.0, False, 20.0, 5.0)]
    old = bound_quality(rows)
    new = bound_quality([rows[0], (3.0, True, 20.0, 5.0)])
    assert all(contains(vertices(old), point) for point in vertices(new))
    partial_old = bound_quality(
        [(1.0, True, 40.0, 10.0), (2.0, False, 20.0, 5.0), (1.0, False, 80.0, 30.0)]
    )
    partial_new = bound_quality(
        [(1.0, True, 40.0, 10.0), (2.0, True, 20.0, 5.0), (1.0, False, 80.0, 30.0)]
    )
    assert all(
        contains(vertices(partial_old), point) for point in vertices(partial_new)
    )
    assert vertices(partial_old) != vertices(partial_new)
    assert new["high_area_fraction"] == 1
    assert vertices(new) == [(F("6.25"), F(25))] * 3
    assert vertices(bound_quality([(1.0, False, 0.0, 0.0)])) == [
        (F(0), F(0)),
        (F(0), F(100)),
        (F(100), F(100)),
    ]


def test_excluded_cell_does_not_change_eligible_denominator() -> None:
    known = cell("a", 56.5, high=True, Pinus=60, Poaceae=40)
    missing = replace(cell("b", 56.5, status="no_data"), longitude=16.5)
    alone = summarize_quality((known,), (0, 100))[0]
    with_missing = summarize_quality((known, missing), (0, 100))[0]
    assert with_missing["bounds"] == alone["bounds"]
    assert with_missing["eligible_grid_ids"] == ["a"]
    assert with_missing["excluded_grid_ids"] == ["b"]
    assert with_missing["excluded_area_km2"] > 0
    wrong = bound_quality([(1.0, True, 40.0, 0.0), (1.0, True, 0.0, 0.0)])
    alone_bounds = alone["bounds"]
    assert alone_bounds is not None
    assert vertices(wrong) != vertices(alone_bounds)
    with pytest.raises(ValueError, match="Duplicate grid identity"):
        summarize_quality((known, known), (0, 100))
    with pytest.raises(ValueError, match="Duplicate grid identity"):
        summarize_quality((known, cell("a", 60.5)), (0, 100))
    with pytest.raises(ValueError, match="Duplicate physical center"):
        summarize_quality((known, cell("other", 56.5)), (0, 100))
    assert summarize_quality((), (0, 100))[0]["bounds"] is None


def test_source_window_consumer_contains_exact_all_cell_pair() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.aggregation import (
        band_index,
        cell_area_km2,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
        WINDOWS,
        load_cells,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
        reconcile_published_cells,
    )

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    if not (
        root / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    ).is_file():
        pytest.skip("retained source repository not selected")
    cells = load_cells(root)
    reconcile_published_cells(root, cells)
    tested = 0
    for window in WINDOWS:
        for band, output in enumerate(summarize_quality(cells, window)):
            eligible = [
                c
                for c in cells
                if (c.younger_bp, c.older_bp) == window
                and band_index(c.latitude, 5) == band
                and c.status == "eligible"
            ]
            if not eligible:
                assert output["bounds"] is None
                continue
            assert output["bounds"] is not None
            area = sum((F.from_float(cell_area_km2(c.latitude)) for c in eligible), F())
            point = tuple(
                sum(
                    (
                        F.from_float(cell_area_km2(c.latitude))
                        * F.from_float(c.estimates[key])
                        for c in eligible
                    ),
                    F(),
                )
                / area
                for key in ("AL", "OL")
            )
            assert len(point) == 2
            assert contains(vertices(output["bounds"]), (point[0], point[1]))
            completion = complete_nested_cover(
                output["bounds"]["joint_support"], point[0], point[1]
            )
            assert (completion is None) == all(c.quality == "high" for c in eligible)
            values = completion if completion is not None else (F(), F())
            for index, key in enumerate(("AL", "OL")):
                rebuilt = (
                    sum(
                        (
                            F.from_float(cell_area_km2(c.latitude))
                            * (
                                F.from_float(c.estimates[key])
                                if c.quality == "high"
                                else values[index]
                            )
                            for c in eligible
                        ),
                        F(),
                    )
                    / area
                )
                assert rebuilt == point[index]
            tested += 1
    assert tested > 0


def test_targets_attainable_by_a_common_low_quality_assignment() -> None:
    support = bound_quality([(1.0, True, 40.0, 10.0), (3.0, False, 20.0, 5.0)])[
        "joint_support"
    ]
    for target in (
        (F(5, 2), F(10)),
        (F(5, 2), F(85)),
        (F(155, 2), F(85)),
        (F(25, 4), F(25)),
    ):
        witness = complete_nested_cover(support, *target)
        assert witness is not None
        al, ol = witness
        assert 0 <= al <= ol <= 100
        assert (F(5, 2) + F(3, 4) * al, F(10) + F(3, 4) * ol) == target
    with pytest.raises(ValueError, match="outside"):
        complete_nested_cover(support, F(55), F(60))
    known = bound_quality([(1.0, True, 40.0, 10.0)])["joint_support"]
    assert complete_nested_cover(known, F(10), F(40)) is None
    with pytest.raises(ValueError, match="outside"):
        complete_nested_cover(known, F(10), F(41))
