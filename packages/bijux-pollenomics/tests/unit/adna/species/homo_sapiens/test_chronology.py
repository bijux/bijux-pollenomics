"""Scientific chronology invariants for duplicate AADR sample rows."""

from collections.abc import Callable

from bijux_pollenomics.adna.domain.models import AdnaSampleRecord
from bijux_pollenomics.adna.species.homo_sapiens import (
    merge_duplicate_samples,
    merge_sample_time_interval,
)


def test_duplicate_merge_preserves_null_chronology(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    left = human_sample(dataset="1240k")
    right = human_sample(dataset="ho")

    merged = merge_duplicate_samples(left, right)

    assert merge_sample_time_interval(left, right) is None
    assert merged.time_start_bp is None
    assert merged.time_end_bp is None
    assert merged.time_mean_bp is None
    assert merged.time_label == ""
    assert merged.datasets == ("1240k", "ho")


def test_duplicate_merge_preserves_zero_and_younger_older_bp_order(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    left = human_sample(dataset="1240k", younger_bp=0, older_bp=0)
    right = human_sample(dataset="ho", younger_bp=100, older_bp=300)

    merged = merge_duplicate_samples(left, right)

    assert (merged.time_start_bp, merged.time_end_bp) == (0, 300)
    assert merged.time_mean_bp == 150
    assert merged.time_label == "0-300 BP"


def test_duplicate_merge_prefers_source_mean_and_label(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    left = human_sample(
        dataset="1240k",
        younger_bp=200,
        older_bp=400,
        mean_bp=275,
        label="source chronology",
    )
    right = human_sample(dataset="ho", younger_bp=100, older_bp=500, mean_bp=300)

    merged = merge_duplicate_samples(left, right)

    assert (merged.time_start_bp, merged.time_end_bp) == (100, 500)
    assert merged.time_mean_bp == 275
    assert merged.time_label == "source chronology"


def test_duplicate_refusal_does_not_expose_a_numeric_interval(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    from dataclasses import replace

    from bijux_pollenomics.adna import AdnaSampleQuery
    from bijux_pollenomics.adna.workflow.runtime import sample_matches_query

    valid = human_sample(dataset="1240k", younger_bp=900, older_bp=1100, mean_bp=1000)
    valid = replace(
        valid,
        chronology=replace(
            valid.chronology,
            date_stddev_bp="30",
            source_mean_bp_text="1000",
            evidence_class="direct_numeric_sample_date",
            precision_posture="sample_precise_interval",
            original_text="900-1100 BP",
        ),
    )
    rejected = human_sample(dataset="ho")
    rejected = replace(
        rejected,
        chronology=replace(
            rejected.chronology,
            refusal_reason_code="invalid_standard_deviation",
            precision_posture="unresolved",
            date_stddev_bp="bad",
            source_mean_bp_text="2000",
            evidence_class="unresolved",
            original_text="invalid source date",
        ),
    )
    query = AdnaSampleQuery(time_start_bp=900, time_end_bp=1100).normalized()
    for left, right in ((valid, rejected), (rejected, valid)):
        merged = merge_duplicate_samples(left, right)
        assert merged.chronology.refusal_reason_code == "invalid_standard_deviation"
        assert (merged.time_start_bp, merged.time_end_bp, merged.time_mean_bp) == (
            None,
            None,
            None,
        )
        assert not sample_matches_query(merged, query)
        assert merged.chronology.date_stddev_bp == "bad"
        assert merged.chronology.source_mean_bp_text == "2000"
        assert merged.chronology.precision_posture == "unresolved"
        assert merged.chronology.evidence_class == "unresolved"
        assert merged.chronology.original_text == "invalid source date"
