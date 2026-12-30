"""Temporal summary multiplicity follows source records, not object identity."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.models import _PointEvidence
from bijux_pollenomics.analysis.fieldwork.evidence_richness.temporal import (
    _summarize_candidate_temporal_context,
)
from bijux_pollenomics.core.temporal_semantics import build_temporal_semantics


def _evidence(record: str) -> _PointEvidence:
    semantics = build_temporal_semantics(
        source_family="synthetic",
        evidence_class="independent_numeric",
        precision_posture="sample_precise_interval",
        comparability_posture="numeric_interval",
        time_start_bp=2500,
        time_end_bp=3500,
        time_mean_bp=3000,
    ).as_dict()
    return _PointEvidence(
        latitude=60,
        longitude=15,
        source_record=record,
        source_layer_key="synthetic",
        time_start_bp=2500,
        time_end_bp=3500,
        time_mean_bp=3000,
        temporal_semantics=semantics,
    )


def test_reconstructed_representations_are_not_new_source_records() -> None:
    candidate = SimpleNamespace(
        latitude=60, longitude=15, lake_registry_id="one", lake_token="one"
    )
    first = _evidence("site:1")
    second = replace(first)
    assert first is not second
    one = _summarize_candidate_temporal_context(candidate, (first, first, second))
    assert len(one) == 1 and one[0].record_count == 1
    assert (
        one[0].temporal_semantics["context_record_count_unit"]
        == "distinct_source_qualified_records_per_layer_window"
    )
    assert (
        "not a count of distinct sites or independent dates"
        in one[0].temporal_semantics["comparison_note"]
    )
    two = _summarize_candidate_temporal_context(
        candidate, (first, second, _evidence("site:2"))
    )
    assert len(two) == 1 and two[0].record_count == 2
    with pytest.raises(ValueError, match="conflicting source-qualified"):
        _summarize_candidate_temporal_context(
            candidate, (first, replace(first, latitude=60.01))
        )
