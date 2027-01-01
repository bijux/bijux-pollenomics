"""Source-owned chronology claims in temporal map projections."""

from collections.abc import Callable

from bijux_pollenomics.adna.domain.models import AdnaSampleRecord
from bijux_pollenomics.adna.species.homo_sapiens import merge_duplicate_samples


def test_overlapping_owned_dates_remain_an_aggregate_in_map_projection(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    from dataclasses import replace
    from typing import Any, cast

    from bijux_pollenomics.reporting.context.points.aadr import build_aadr_point_layer
    from bijux_pollenomics.reporting.map_document.temporal_admission import (
        feature_occurrence_intervals,
    )

    left = human_sample(dataset="1240k", younger_bp=1000, older_bp=2000, mean_bp=1500)
    right = human_sample(dataset="ho", younger_bp=1500, older_bp=3000, mean_bp=2250)
    left = replace(
        left,
        chronology=replace(
            left.chronology, precision_posture="sample_precise_interval"
        ),
    )
    right = replace(
        right,
        chronology=replace(
            right.chronology, precision_posture="sample_precise_interval"
        ),
    )
    for first, second in ((left, right), (right, left)):
        sample = merge_duplicate_samples(first, second)
        assert sample.chronology.precision_posture == "sample_coverage_envelope"
        assert sample.time_mean_bp is None
        assert sample.time_label == "1000-3000 BP (envelope of separate date claims)"
        layer = build_aadr_point_layer([sample], version="controlled")
        (feature,) = cast(list[dict[str, Any]], layer["features"])
        assert feature_occurrence_intervals(feature) == (
            (1000.0, 2000.0),
            (1500.0, 3000.0),
        )
