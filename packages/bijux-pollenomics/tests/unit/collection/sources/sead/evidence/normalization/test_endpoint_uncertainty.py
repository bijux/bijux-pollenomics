"""Site and source-record views retain the same endpoint caveats."""

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_temporal_semantics import (
    build_sead_temporal_semantics,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
    group_site_temporal_rows,
)


@pytest.mark.parametrize(
    "low,high", [(False, False), (True, False), (False, True), (True, True)]
)
def test_site_and_record_keep_endpoint_uncertainty(low: bool, high: bool) -> None:
    row = {
        "analysis_dating_range_id": 1,
        "analysis_entity_id": 2,
        "age_type": "cal bp",
        "time_start_bp": 100,
        "time_end_bp": 200,
        "low_is_uncertain": low,
        "high_is_uncertain": high,
    }
    site = {"site_id": 1, "dating_range_rows": [row]}
    semantics = build_sead_temporal_semantics(site, time_interval=(100, 200))
    record = group_site_temporal_rows(site)[0]
    expected = ("Upstream range bound marked uncertain",) if low or high else ()
    assert tuple(semantics["uncertainty_notes"]) == expected
    assert record["uncertainty_notes"] == expected
    assert semantics["comparability_posture"] == (
        "numeric_interval_with_caveat" if low or high else "numeric_interval"
    )
