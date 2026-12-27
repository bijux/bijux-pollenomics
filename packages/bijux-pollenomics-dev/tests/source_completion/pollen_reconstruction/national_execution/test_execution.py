"""Fresh-process observations preserve products across order and interruption."""

from dataclasses import replace

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.execution import (
    run_observed_batch,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.observed_workers import (
    compute_observed_site,
    prepare_observed_jobs,
)

from .test_observed_workers import ROOT, inputs


def test_spawned_products_equal_independent_serial_and_reordered_products() -> None:
    counts, frame = inputs()
    jobs = prepare_observed_jobs(counts, frame, ROOT)
    independent = tuple(compute_observed_site(job) for job in jobs)
    batch = run_observed_batch(jobs[::-1], max_workers=2)
    assert batch.products == independent
    assert not batch.failures and not batch.not_attempted
    assert batch.max_in_flight <= 2


def test_interruption_and_remaining_jobs_reproduce_clean_products() -> None:
    counts, frame = inputs()
    jobs = prepare_observed_jobs(counts, frame, ROOT)
    interrupted = run_observed_batch(jobs, max_workers=1, interrupt_after=1)
    assert interrupted.not_attempted == (2,)
    remaining = tuple(job for job in jobs if job.site_id in interrupted.not_attempted)
    resumed = run_observed_batch(remaining, max_workers=1)
    assert interrupted.products + resumed.products == tuple(
        compute_observed_site(job) for job in jobs
    )


def test_technical_failure_is_not_a_valid_or_omitted_result() -> None:
    counts, frame = inputs()
    jobs = prepare_observed_jobs(counts, frame, ROOT)
    invalid = replace(jobs[0], counts_bytes=b"{}")
    batch = run_observed_batch((invalid, jobs[1]), max_workers=1)
    assert tuple(row.site_id for row in batch.products) == (2,)
    assert tuple(row.site_id for row in batch.failures) == (1,)
    assert not batch.not_attempted


def test_duplicate_requests_and_invalid_limits_refuse_before_spawn() -> None:
    counts, frame = inputs()
    jobs = prepare_observed_jobs(counts, frame, ROOT)
    with pytest.raises(ValueError, match="repeats"):
        run_observed_batch((jobs[0], jobs[0]), max_workers=1)
    with pytest.raises(ValueError, match="positive integer"):
        run_observed_batch(jobs, max_workers=True)
    with pytest.raises(ValueError, match="nonnegative"):
        run_observed_batch(jobs, max_workers=1, interrupt_after=-1)
    assert run_observed_batch(jobs, max_workers=1, interrupt_after=0).not_attempted == (
        1,
        2,
    )
