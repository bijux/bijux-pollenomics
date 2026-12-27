"""The maintained entry point reassesses sources before consulting prior products."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import tempfile

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution import (
    run,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.assessments import (
    assess_requests,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.checkpoints import (
    write_checkpoint,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.execution import (
    ObservationBatch,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.observed_workers import (
    compute_observed_site,
    prepare_observed_jobs,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.scenarios import (
    chronology_scenarios,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.source_preparation import (
    SourceSettings,
)

from .test_observed_workers import ROOT, inputs
from .test_product_requests import frame


def test_source_refusal_precedes_even_reading_an_invalid_resume_manifest() -> None:
    parent = ROOT / "artifacts/national-entry-point-tests"
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="source-refusal-", dir=parent) as name:
        directory = Path(name)
        previous = directory / "previous.json"
        previous.write_bytes(b"not json or a permission grant")
        missing = directory / "missing-source-capture.json"
        settings = SourceSettings(
            directory / "raw",
            directory / "normalized",
            directory / "register.parquet",
            "a" * 64,
            directory / "screen.json",
            directory / "policy.html",
            missing,
            "b" * 64,
            directory / "public",
        )
        with pytest.raises(FileNotFoundError) as failure:
            run.build_run(
                ROOT,
                directory / "release",
                settings,
                resume_manifest=previous,
                trusted_resume_sha256=sha256(previous.read_bytes()).hexdigest(),
                verify_execution=False,
            )
        assert Path(failure.value.filename).name == missing.name
        assert not (directory / "release").exists()


def test_substituted_preparation_callable_refuses_before_source_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(run, "prepare_observations", chronology_scenarios)
    with pytest.raises(ValueError, match="foreign callable owner"):
        run._owner_pins(ROOT)


def test_stale_rights_checkpoint_is_not_a_successful_or_missing_site(
    tmp_path: Path,
) -> None:
    counts, registered = inputs()
    jobs = prepare_observed_jobs(counts, registered, ROOT)
    old_root = tmp_path / "retained-release"
    old_root.mkdir()
    references = {}
    for job in jobs:
        relative = f"site-{job.site_id}"
        checkpoint = write_checkpoint(
            old_root / relative, job, compute_observed_site(job)
        )
        references[str(job.site_id)] = {
            "relative_directory": relative,
            "receipt_sha256": checkpoint.receipt_sha256,
        }
    changed = replace(jobs[1], effective_authority_sha256="d" * 64)
    (old_root / "site-2/observations.csv").unlink()
    prepared = replace(frame(), jobs=(jobs[0], changed))
    cached, decisions = run._resume(prepared, {"checkpoints": references}, old_root)
    assert set(cached) == {1}
    assert decisions[1]["site_id"] == 2
    assert decisions[1]["status"] == "stale_or_invalid_recompute"


def test_complete_status_accounting_does_not_claim_regional_or_local_fits() -> None:
    counts, registered = inputs()
    jobs = prepare_observed_jobs(counts, registered, ROOT)
    prepared = replace(
        frame(),
        jobs=jobs,
        authority_bytes=b'{"permitted":{"neotoma:dataset:100":{},"neotoma:dataset:200":{}}}',
    )
    batch = ObservationBatch(
        tuple(compute_observed_site(job) for job in jobs), (), (), 0.0, 1
    )
    rows, complete = assess_requests(prepared, chronology_scenarios(prepared), batch)
    assert complete["request_audit"]["operationally_complete"] is True
    assert len(rows) == 2 * 25 * 3 + 2 + 4 * 25 * 2 * 3
    assert complete["actual_regional_local_fits"] == 0
    assert complete["scientific_admission"] is False
    assert (
        complete["request_audit"]["stages"]["native_depth_observations"]["valid"] == 2
    )
    assert (
        complete["request_audit"]["stages"]["regional_reveals"]["ineligible"]
        == 4 * 25 * 2
    )
    missing = replace(batch, products=batch.products[:1], not_attempted=(2,))
    assert (
        assess_requests(prepared, chronology_scenarios(prepared), missing)[1][
            "request_audit"
        ]["operationally_complete"]
        is False
    )


def test_effective_count_refusal_does_not_become_a_permitted_dependency() -> None:
    counts, registered = inputs()
    jobs = prepare_observed_jobs(counts, registered, ROOT)
    prepared = replace(
        frame(),
        jobs=jobs,
        authority_bytes=b'{"permitted":{"neotoma:dataset:100":{}},"blocked":{"neotoma:dataset:200":"controlled_refusal"}}',
    )
    states = {state.product_id: state for state in run._states(prepared)}
    assert states["native-observed:1"].permitted is True
    assert states["native-observed:2"].permitted is False
