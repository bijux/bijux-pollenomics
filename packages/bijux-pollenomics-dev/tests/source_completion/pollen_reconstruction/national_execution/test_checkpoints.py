"""Checkpoint reuse requires current prepared inputs and intact private peers."""

from dataclasses import replace
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology import quality
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution import (
    observed_workers,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.checkpoints import (
    read_checkpoint,
    write_checkpoint,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.observed_workers import (
    compute_observed_site,
    prepare_observed_jobs,
)

from .test_observed_workers import ROOT, inputs


def test_checkpoint_roundtrip_preserves_products_and_private_modes(
    tmp_path: Path,
) -> None:
    counts, frame = inputs()
    job = prepare_observed_jobs(counts, frame, ROOT)[0]
    product = compute_observed_site(job)
    reference = write_checkpoint(tmp_path / "observed-attempt", job, product)
    assert read_checkpoint(reference, job) == product
    assert all(
        not path.stat().st_mode & 0o077 for path in Path(reference.directory).rglob("*")
    )


@pytest.mark.parametrize("mutation", ["source", "owner", "code", "rights"])
def test_stale_checkpoint_refuses_before_reading_product_values(
    tmp_path: Path, mutation: str
) -> None:
    counts, frame = inputs()
    job = prepare_observed_jobs(counts, frame, ROOT)[0]
    reference = write_checkpoint(
        tmp_path / "observed-attempt", job, compute_observed_site(job)
    )
    variants = {
        "source": replace(job, counts_bytes=job.counts_bytes + b" "),
        "owner": replace(job, native_owner_sha256="b" * 64),
        "code": replace(job, producer_pins=(("foreign-source.py", "c" * 64),)),
        "rights": replace(job, effective_authority_sha256="d" * 64),
    }
    # A missing peer proves identity refusal precedes value retrieval.
    (Path(reference.directory) / "observations.csv").unlink()
    with pytest.raises(ValueError, match="stale"):
        read_checkpoint(reference, variants[mutation])


@pytest.mark.parametrize("mutation", ["peer", "receipt", "extra"])
def test_changed_or_extended_checkpoint_cannot_be_a_valid_retry(
    tmp_path: Path, mutation: str
) -> None:
    counts, frame = inputs()
    job = prepare_observed_jobs(counts, frame, ROOT)[0]
    reference = write_checkpoint(
        tmp_path / "observed-attempt", job, compute_observed_site(job)
    )
    root = Path(reference.directory)
    if mutation == "peer":
        (root / "observations.csv").write_bytes(b"changed")
    elif mutation == "receipt":
        (root / "receipt.json").write_bytes(b"{}")
    else:
        (root / "unowned.csv").write_bytes(b"extra")
    with pytest.raises(ValueError):
        read_checkpoint(reference, job)


@pytest.mark.parametrize("change", ["helper_bytes", "runtime_contract"])
def test_helper_only_change_refuses_reuse_and_allows_explicit_recomputation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    counts, frame = inputs()
    original = prepare_observed_jobs(counts, frame, ROOT)[0]
    original_product = compute_observed_site(original)
    checkpoint = write_checkpoint(
        tmp_path / "original-attempt", original, original_product
    )
    if change == "helper_bytes":

        def changed_helper(path: Path, *, max_bytes: int) -> bytes:
            content = read_regular_file(path, max_bytes=max_bytes)
            return (
                content + b"\n# controlled helper byte difference\n"
                if path.name == "source_support.py"
                else content
            )

        monkeypatch.setattr(observed_workers, "read_regular_file", changed_helper)
    else:
        monkeypatch.setitem(
            quality.SOURCE_PROFILE, "name", "controlled_runtime_depth_contract"
        )
    current = prepare_observed_jobs(counts, frame, ROOT)[0]
    assert current.fingerprint != original.fingerprint
    with pytest.raises(ValueError, match="stale"):
        read_checkpoint(checkpoint, current)
    recomputed = compute_observed_site(current)
    assert recomputed.site_id == original.site_id
    if change == "runtime_contract":
        assert recomputed.identity != original_product.identity
