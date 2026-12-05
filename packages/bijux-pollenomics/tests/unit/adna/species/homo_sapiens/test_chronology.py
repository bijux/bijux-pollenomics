"""Scientific chronology invariants for duplicate AADR sample rows."""

from collections.abc import Callable

import pytest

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
        full_date="valid full date",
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
        full_date="refused full date",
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
        assert merged.full_date == "refused full date"


def test_time_query_reconciles_refused_duplicate_before_filtering(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    from dataclasses import replace
    from types import SimpleNamespace

    from bijux_pollenomics.adna import AdnaSampleQuery
    from bijux_pollenomics.adna.species.homo_sapiens.loading import (
        load_homo_sapiens_samples,
    )
    from bijux_pollenomics.adna.workflow.runtime import sample_matches_query

    valid = human_sample(dataset="1240k", younger_bp=900, older_bp=1100, mean_bp=1000)
    refused = human_sample(dataset="ho")
    refused = replace(
        refused,
        chronology=replace(
            refused.chronology,
            refusal_reason_code="invalid_standard_deviation",
            date_stddev_bp="bad",
        ),
    )
    query = AdnaSampleQuery(time_start_bp=900, time_end_bp=1100).normalized()
    manifest = SimpleNamespace(species=SimpleNamespace(latin_name="Homo sapiens"))
    for rows in ((valid, refused), (refused, valid)):
        samples, counts = load_homo_sapiens_samples(
            manifest=manifest,
            query=query,
            cache_key=(),
            release_loader=lambda _, selected_rows=rows: selected_rows,
            country_loader=lambda _: {},
            sample_matcher=sample_matches_query,
        )
        assert samples == []
        assert not counts


def test_dataset_filter_scopes_refused_duplicate_to_selected_rows(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    from dataclasses import replace
    from types import SimpleNamespace

    from bijux_pollenomics.adna import AdnaSampleQuery
    from bijux_pollenomics.adna.species.homo_sapiens.loading import (
        load_homo_sapiens_samples,
    )
    from bijux_pollenomics.adna.workflow.runtime import sample_matches_query

    valid = human_sample(dataset="1240k", younger_bp=900, older_bp=1100, mean_bp=1000)
    refused = human_sample(dataset="ho")
    refused = replace(
        refused,
        chronology=replace(
            refused.chronology, refusal_reason_code="invalid_standard_deviation"
        ),
    )
    query = AdnaSampleQuery(
        dataset_names=("1240k",), time_start_bp=900, time_end_bp=1100
    )
    manifest = SimpleNamespace(species=SimpleNamespace(latin_name="Homo sapiens"))
    for rows in ((valid, refused), (refused, valid)):
        samples, counts = load_homo_sapiens_samples(
            manifest=manifest,
            query=query,
            cache_key=(),
            release_loader=lambda _, selected_rows=rows: selected_rows,
            country_loader=lambda _: {},
            sample_matcher=sample_matches_query,
        )
        assert len(samples) == 1
        assert samples[0].datasets == ("1240k",)
        assert counts == {"1240k": 1}


def test_time_query_excludes_out_of_window_duplicate_source_rows(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.adna import AdnaSampleQuery
    from bijux_pollenomics.adna.species.homo_sapiens.loading import (
        load_homo_sapiens_samples,
    )
    from bijux_pollenomics.adna.workflow.runtime import sample_matches_query

    inside = human_sample(dataset="1240k", younger_bp=900, older_bp=1100, mean_bp=1000)
    outside = human_sample(dataset="ho", younger_bp=2000, older_bp=2100, mean_bp=2050)
    query = AdnaSampleQuery(time_start_bp=900, time_end_bp=1100)
    manifest = SimpleNamespace(species=SimpleNamespace(latin_name="Homo sapiens"))
    for rows in ((inside, outside), (outside, inside)):
        samples, counts = load_homo_sapiens_samples(
            manifest=manifest,
            query=query,
            cache_key=(),
            release_loader=lambda _, selected_rows=rows: selected_rows,
            country_loader=lambda _: {},
            sample_matcher=sample_matches_query,
        )
        assert len(samples) == 1
        assert samples[0].datasets == ("1240k",)
        assert (samples[0].time_start_bp, samples[0].time_end_bp) == (900, 1100)
        assert counts == {"1240k": 1}


def test_unmatched_conflicting_refusals_do_not_abort_time_query(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    from dataclasses import replace
    from types import SimpleNamespace

    from bijux_pollenomics.adna import AdnaSampleQuery
    from bijux_pollenomics.adna.species.homo_sapiens.loading import (
        load_homo_sapiens_samples,
    )
    from bijux_pollenomics.adna.workflow.runtime import sample_matches_query

    left = human_sample(dataset="1240k")
    right = human_sample(dataset="ho")
    left = replace(
        left, chronology=replace(left.chronology, refusal_reason_code="invalid_mean_bp")
    )
    right = replace(
        right,
        chronology=replace(
            right.chronology, refusal_reason_code="invalid_standard_deviation"
        ),
    )
    manifest = SimpleNamespace(species=SimpleNamespace(latin_name="Homo sapiens"))
    samples, counts = load_homo_sapiens_samples(
        manifest=manifest,
        query=AdnaSampleQuery(time_start_bp=900, time_end_bp=1100),
        cache_key=(),
        release_loader=lambda _: (left, right),
        country_loader=lambda _: {},
        sample_matcher=sample_matches_query,
    )
    assert samples == []
    assert not counts


@pytest.mark.parametrize(
    ("bounds", "expected_datasets", "expected_counts"),
    [
        ((None, None), ("1240k", "ho"), {"1240k": 1, "ho": 1}),
        ((900, 2100), ("1240k", "ho"), {"1240k": 1, "ho": 1}),
        ((1200, 1900), (), {}),
        ((2000, 2100), ("ho",), {"ho": 1}),
    ],
)
def test_time_query_keeps_source_row_memberships_and_counts_aligned(
    human_sample: Callable[..., AdnaSampleRecord],
    bounds: tuple[int | None, int | None],
    expected_datasets: tuple[str, ...],
    expected_counts: dict[str, int],
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.adna import AdnaSampleQuery
    from bijux_pollenomics.adna.species.homo_sapiens.loading import (
        load_homo_sapiens_samples,
    )
    from bijux_pollenomics.adna.workflow.runtime import sample_matches_query

    rows = (
        human_sample(dataset="1240k", younger_bp=900, older_bp=1100),
        human_sample(dataset="ho", younger_bp=2000, older_bp=2100),
    )
    manifest = SimpleNamespace(species=SimpleNamespace(latin_name="Homo sapiens"))
    for ordered_rows in (rows, rows[::-1]):
        samples, counts = load_homo_sapiens_samples(
            manifest=manifest,
            query=AdnaSampleQuery(time_start_bp=bounds[0], time_end_bp=bounds[1]),
            cache_key=(),
            release_loader=lambda _, selected_rows=ordered_rows: selected_rows,
            country_loader=lambda _: {},
            sample_matcher=sample_matches_query,
        )
        assert (samples[0].datasets if samples else ()) == expected_datasets
        assert counts == expected_counts


def test_different_refused_duplicate_chronologies_do_not_lose_source_evidence(
    human_sample: Callable[..., AdnaSampleRecord],
) -> None:
    from dataclasses import replace

    left = human_sample(dataset="1240k")
    right = human_sample(dataset="ho")
    left = replace(
        left,
        chronology=replace(
            left.chronology,
            refusal_reason_code="invalid_mean_bp",
            source_mean_bp_text="bad",
        ),
    )
    right = replace(
        right,
        chronology=replace(
            right.chronology,
            refusal_reason_code="invalid_standard_deviation",
            date_stddev_bp="bad",
        ),
    )
    for first, second in ((left, right), (right, left)):
        with pytest.raises(ValueError, match="conflicting refused chronologies"):
            merge_duplicate_samples(first, second)
