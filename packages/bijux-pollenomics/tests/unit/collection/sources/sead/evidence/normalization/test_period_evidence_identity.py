"""SEAD site envelopes retain their source evidence class."""

import pytest

from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    occurrence_support_intervals,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_temporal_semantics import (
    build_sead_temporal_semantics,
)
from bijux_pollenomics.reporting.context.time import feature_time_payload


@pytest.mark.parametrize(
    ("numeric", "periods", "display", "posture", "admitted"),
    [
        ((None, None), True, (0, 10000), "contextual_label_only", False),
        ((100, 200), False, (100, 200), "numeric_interval", True),
        ((100, 200), True, (100, 200), "mixed_interval_and_context", True),
        ((None, None), False, None, "unresolved", False),
    ],
)
def test_period_and_numeric_support_remain_distinct_through_filter(
    numeric, periods, display, posture, admitted
) -> None:
    row = {
        "site_id": 5070,
        "relative_period_rows": [{"relative_age_label": "Holocene"}] if periods else [],
        "numeric_time_start_bp": numeric[0],
        "numeric_time_end_bp": numeric[1],
    }
    semantics = build_sead_temporal_semantics(row, time_interval=display)
    assert semantics["comparability_posture"] == posture
    properties = {
        "time_start_bp": display[0] if display else None,
        "time_end_bp": display[1] if display else None,
        "temporal_semantics": semantics,
    }
    result = feature_time_payload(properties)
    assert (result["time_start_bp"] is not None) is admitted
    if not admitted and display is not None:
        assert not occurrence_support_intervals(
            source_layer_key="sead-sites",
            temporal_semantics=semantics,
            time_start_bp=display[0],
            time_end_bp=display[1],
        )
    if periods and not admitted:
        assert semantics["original_labels"] == ["Holocene"]
        assert display == (0, 10000)  # Explicitly contextual view remains available.


def test_legacy_period_envelope_without_numeric_provenance_is_not_assumed_numeric() -> (
    None
):
    row = {"relative_period_rows": [{"relative_age_label": "Holocene"}]}
    assert (
        build_sead_temporal_semantics(row, time_interval=(0, 10000))[
            "comparability_posture"
        ]
        == "contextual_label_only"
    )


def test_numeric_provenance_cannot_admit_a_different_contextual_envelope() -> None:
    row = {
        "relative_period_rows": [{"relative_age_label": "Holocene"}],
        "numeric_time_start_bp": 100,
        "numeric_time_end_bp": 200,
    }
    with pytest.raises(ValueError, match="intervals disagree"):
        build_sead_temporal_semantics(row, time_interval=(0, 10000))
