"""Review metadata distinguishes unreported values from observed zero."""

from typing import cast

from bijux_pollenomics.collection.sources.landclim.review import (
    _integer,
    _string_list,
    build_landclim_spatiotemporal_review,
)


def test_invalid_counts_and_missing_reference_keys_remain_unknown() -> None:
    assert _integer(None) is None
    assert _integer(True) is None
    assert _integer(float("nan")) is None
    assert _integer(float("inf")) is None
    assert _integer(0) == 0
    assert _integer("12") == 12
    assert _string_list([None, "  reference  ", "", 0]) == ["reference"]


def test_review_retains_unknown_counts_and_real_zero() -> None:
    features = [
        {
            "properties": {
                "dataset_id": "a",
                "time_start_bp": start,
                "time_end_bp": 100,
                "time_label": label,
                "bibliography_reference_keys": [None],
            }
        }
        for start, label in [(None, "unknown"), (0, "observed"), (True, "invalid")]
    ]
    review = build_landclim_spatiotemporal_review(
        [],
        {"features": features},
        {"reference_count": None, "datasets": [{"dataset_id": "a"}]},
    )
    assert review["reference_count"] is None
    assert review["numeric_temporal_grid_feature_count"] == 1
    assert review["bibliography_linked_temporal_grid_feature_count"] == 0
    rows = cast(list[dict[str, object]], review["rows"])
    assert rows[0]["temporal_window_count"] == 3
