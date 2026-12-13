"""Representative geometry must retain every coordinate and every hole."""

import pytest

from bijux_pollenomics.collection.spatial import geometry_to_representative_point


@pytest.mark.parametrize("reverse", [False, True])
def test_multipolygon_ranks_net_planar_area_independent_of_winding(
    reverse: bool,
) -> None:
    exterior = [[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]
    hole = [[0.05, 0.05], [1.95, 0.05], [1.95, 1.95], [0.05, 1.95], [0.05, 0.05]]
    solid = [[10, 0], [11, 0], [11, 1], [10, 1], [10, 0]]
    if reverse:
        exterior, hole, solid = exterior[::-1], hole[::-1], solid[::-1]
    result = geometry_to_representative_point(
        {"type": "MultiPolygon", "coordinates": [[exterior, hole], [solid]]}
    )
    assert result == (10.5, 0.5, "MultiPolygon")


def test_fallback_refuses_bad_branch_without_dropping_valid_line() -> None:
    assert (
        geometry_to_representative_point(
            {"type": "LineString", "coordinates": [[18.4, 57.4], [True, 57.6]]}
        )
        is None
    )
    result = geometry_to_representative_point(
        {"type": "LineString", "coordinates": [[18.4, 57.4, 7], [18.6, 57.6, 9]]}
    )
    assert result is not None
    assert result[:2] == pytest.approx((18.5, 57.5))
    assert result[2] == "LineString"
