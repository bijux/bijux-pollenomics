"""Compare actual native-depth checkpoint reuse with clean computation."""

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution import (
    run,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.checkpoints import (
    write_checkpoint,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.observed_workers import (
    ObservedJob,
    compute_observed_site,
    prepare_observed_jobs,
)

from .test_observed_workers import ROOT, inputs
from .test_product_requests import frame


def _references(root: Path, jobs: tuple[ObservedJob, ...]) -> dict[str, dict[str, str]]:
    result = {}
    for job in jobs:
        relative = f"site-{job.site_id}"
        checkpoint = write_checkpoint(root / relative, job, compute_observed_site(job))
        result[str(job.site_id)] = {
            "relative_directory": relative,
            "receipt_sha256": checkpoint.receipt_sha256,
        }
    return result


def test_actual_replay_reuses_only_unchanged_site_and_matches_clean_bytes(
    tmp_path: Path,
) -> None:
    counts, registered = inputs()
    initial = prepare_observed_jobs(counts, registered, ROOT)
    root = tmp_path / "attempt"
    root.mkdir()
    references = _references(root, initial)
    changed = deepcopy(counts)
    # Change a value, not the number of rows, and leave the first site's owner intact.
    changed["observations"][1]["exact_numeric_value"] = "1"
    assert len(changed["observations"]) == len(counts["observations"])
    current = prepare_observed_jobs(changed, registered, ROOT)
    assert current[0].fingerprint == initial[0].fingerprint
    assert current[1].fingerprint != initial[1].fingerprint
    prepared = replace(frame(), jobs=current)
    cached, dispositions = run._resume(prepared, {"checkpoints": references}, root)
    assert [r["status"] for r in dispositions] == [
        "reused_after_fresh_source_assessment",
        "stale_or_invalid_recompute",
    ]
    jobs = {job.site_id: job for job in current}
    order = [job.site_id for job in current]
    clean, fresh = run._assemble_observed_batch(
        jobs, order, {}, max_workers=1, stop_after=None
    )
    replayed, computed = run._assemble_observed_batch(
        jobs, order, cached, max_workers=1, stop_after=None
    )
    assert len(fresh.products) == 2 and len(computed.products) == 1
    assert not clean.failures and not replayed.failures
    assert not clean.not_attempted and not replayed.not_attempted
    for expected, actual in zip(clean.products, replayed.products, strict=True):
        # Compare the actual named peers and their bytes independently of the product identity property.
        assert expected.site_id == actual.site_id
        assert expected.native_owner_sha256 == actual.native_owner_sha256
        assert expected.summary_bytes == actual.summary_bytes
        assert dict(expected.peers) == dict(actual.peers)
        assert {name: sha256(data).hexdigest() for name, data in expected.peers} == {
            name: sha256(data).hexdigest() for name, data in actual.peers
        }


def test_missing_peer_is_recomputed_even_when_job_and_receipt_are_unchanged(
    tmp_path: Path,
) -> None:
    counts, registered = inputs()
    jobs = prepare_observed_jobs(counts, registered, ROOT)
    root = tmp_path / "attempt"
    root.mkdir()
    references = _references(root, jobs)
    (root / "site-2" / "observations.csv").unlink()
    cached, dispositions = run._resume(
        replace(frame(), jobs=jobs), {"checkpoints": references}, root
    )
    assert set(cached) == {1}
    assert dispositions[1]["status"] == "stale_or_invalid_recompute"
    batch, computed = run._assemble_observed_batch(
        {job.site_id: job for job in jobs},
        [job.site_id for job in jobs],
        cached,
        max_workers=1,
        stop_after=None,
    )
    assert not batch.failures and not batch.not_attempted
    assert tuple(product.site_id for product in computed.products) == (2,)
    assert batch.products == tuple(compute_observed_site(job) for job in jobs)
