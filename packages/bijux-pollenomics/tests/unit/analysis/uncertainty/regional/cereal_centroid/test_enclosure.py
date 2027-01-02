"""Exact hand-calculated controls for synthetic centroid enclosures."""

from dataclasses import replace
from fractions import Fraction as Q
from typing import cast

import pytest

from bijux_pollenomics.analysis.uncertainty.regional.cereal_centroid.enclosure import (
    Cell,
    Cover,
    Result,
    Scenario,
    enclose,
)


def _calculate(cells: tuple[Cell, ...], *scenarios: Scenario) -> Result:
    return enclose(
        cells,
        scenarios,
        crs="synthetic metre grid",
        distance_lower_factor=Q(1),
        distance_upper_factor=Q(1),
    )


def _case() -> tuple[tuple[Cell, ...], Scenario]:
    cells = (
        Cell("west", Q(0), Q(0), Q(0), Q(0)),
        Cell("east", Q(10), Q(0), Q(0), Q(0)),
    )
    scenario = Scenario(
        "shift",
        "age",
        "ppe",
        "geometry",
        "earlier",
        "later",
        (Cover("west", Q(1), Q(1)), Cover("east", Q(1), Q(0))),
        (Cover("west", Q(1), Q(0)), Cover("east", Q(1), Q(1))),
    )
    return cells, scenario


def test_equal_area_displacement_and_fixed_total_point_witness() -> None:
    cells, scenario = _case()
    r = _calculate(cells, scenario)
    row = r.scenarios[0]
    assert row.before.cereal_area == row.after.cereal_area == Q(1)
    assert (row.before.xmin, row.after.xmin) == (Q(0), Q(10))
    assert r.distance_squared_lower == r.distance_squared_upper == Q(100)
    assert r.before.cereal_area is None  # union envelope does not invent a total


def test_different_totals_same_center_and_joint_scenarios() -> None:
    cells, scenario = _case()
    fixed = replace(
        scenario,
        identity="same-center",
        after=(Cover("west", Q(2), Q(1)), Cover("east", Q(1), Q(0))),
    )
    r = _calculate(cells, scenario, fixed)
    assert r.scenarios[1].before.cereal_area == Q(1)
    assert r.scenarios[1].after.cereal_area == Q(2)
    assert (
        r.scenarios[1].distance_squared_lower
        == r.scenarios[1].distance_squared_upper
        == Q(0)
    )
    assert (r.distance_squared_lower, r.distance_squared_upper) == (Q(0), Q(100))
    assert (r.after.xmin, r.after.xmax) == (Q(0), Q(10))


def test_subcell_outer_bound_coast_and_distance_distortion() -> None:
    cells, scenario = _case()
    cells = (replace(cells[0], radius_x=Q(1)), replace(cells[1], radius_x=Q(2)))
    # Coastal land areas change only as part of a whole paired scenario.
    coast = replace(
        scenario,
        identity="coast",
        after=(Cover("west", Q(1), Q(1)), Cover("east", Q(1, 2), Q(1))),
    )
    r = enclose(
        cells,
        (scenario, coast),
        crs="synthetic projected metres",
        distance_lower_factor=Q(9, 10),
        distance_upper_factor=Q(11, 10),
    )
    assert (r.scenarios[0].before.xmin, r.scenarios[0].before.xmax) == (Q(-1), Q(1))
    assert (r.scenarios[0].after.xmin, r.scenarios[0].after.xmax) == (Q(8), Q(12))
    assert (
        r.scenarios[0].distance_squared_lower,
        r.scenarios[0].distance_squared_upper,
    ) == (Q(49) * Q(81, 100), Q(169) * Q(121, 100))
    # Hand-weighted coastal center is 10/3 with subcell radius 4/3.
    assert (r.scenarios[1].after.xmin, r.scenarios[1].after.xmax) == (Q(2), Q(14, 3))


def test_missing_unresolved_zero_and_geographic_coordinates_are_refused() -> None:
    cells, scenario = _case()
    with pytest.raises(ValueError, match="requires"):
        _calculate(cells, replace(scenario, after=scenario.after[:1]))
    with pytest.raises(ValueError, match="zero compatible"):
        _calculate(
            cells,
            replace(
                scenario, after=tuple(replace(v, fraction=Q(0)) for v in scenario.after)
            ),
        )
    with pytest.raises(ValueError, match="exact and valid"):
        _calculate(
            cells,
            replace(
                scenario,
                after=(
                    replace(scenario.after[0], land_area=cast(Q, None)),
                    scenario.after[1],
                ),
            ),
        )
    with pytest.raises(ValueError, match="period supports"):
        _calculate(
            cells,
            scenario,
            replace(scenario, identity="other", after_period="different"),
        )
    for crs in ("EPSG:4326", "EPSG:4269", "OGC:CRS84", "EPSG:2263", "invalid"):
        with pytest.raises(ValueError, match="projected CRS"):
            enclose(
                cells,
                (scenario,),
                crs=crs,
                distance_lower_factor=Q(1),
                distance_upper_factor=Q(1),
            )
    assert enclose(
        cells,
        (scenario,),
        crs="EPSG:3006",
        distance_lower_factor=Q(9, 10),
        distance_upper_factor=Q(11, 10),
    ).distance_squared_lower == Q(81)
    with pytest.raises(ValueError, match="distortion"):
        enclose(
            cells,
            (scenario,),
            crs="EPSG:3006",
            distance_lower_factor=Q(0),
            distance_upper_factor=Q(1),
        )
