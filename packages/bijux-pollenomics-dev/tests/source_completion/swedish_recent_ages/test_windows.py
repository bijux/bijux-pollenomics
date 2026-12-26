"""Recent source points are not silently folded into a reference window."""

import pytest

from bijux_pollenomics_dev.source_completion.land_use.kk10.raster import annual_indices
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.windows import (
    recent_window,
)

from .test_claims import claim


@pytest.mark.parametrize(
    ("point", "younger", "older", "window", "support", "crossed"),
    [
        (
            -7.4,
            None,
            None,
            "post_1950_source_point",
            "point_only_no_source_interval",
            [],
        ),
        (0, 0, 0, "0_to_100_bp", "source_interval_within_one_region", []),
        (19, -1, 30, "0_to_100_bp", "source_interval_spans_boundaries", [0]),
        (74, 60, 100, "0_to_100_bp", "source_interval_spans_boundaries", [100]),
        (100, None, None, "outside_recent_window", "point_only_no_source_interval", []),
        (
            185,
            -1,
            342,
            "outside_recent_window",
            "source_interval_spans_boundaries",
            [0, 100],
        ),
    ],
)
def test_source_point_membership_preserves_interval_ambiguity(
    point: float,
    younger: float | None,
    older: float | None,
    window: str,
    support: str,
    crossed: list[int],
) -> None:
    value = recent_window(claim(point, younger, older))
    assert value == {
        "point_window": window,
        "interval_support": support,
        "crossed_boundaries_bp": crossed,
        "chronology_selected": False,
    }


def test_kk10_native_axis_is_not_extended_by_later_core() -> None:
    assert annual_indices(100, 101) == [7900]
    for lower, upper in [(-1, 0), (0, 100)]:
        with pytest.raises(ValueError, match="native annual axis"):
            annual_indices(lower, upper)
    assert (
        recent_window(claim(-7.4, None, None))["point_window"]
        == "post_1950_source_point"
    )
