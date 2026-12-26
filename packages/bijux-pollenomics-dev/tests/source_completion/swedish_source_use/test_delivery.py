"""Private source-use products cannot replace or escape existing artifacts."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.swedish_source_use.delivery import (
    write_review_bundle,
)


def test_output_boundary_refuses_existing_and_external_destinations(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repository"
    artifacts = root / "artifacts"
    artifacts.mkdir(parents=True)
    existing = artifacts / "existing"
    existing.mkdir()
    common = {
        "repository": root,
        "raw_root": root,
        "normalized_root": root,
        "register": root,
        "register_sha256": "a" * 64,
        "policy": root,
        "capture": root,
        "capture_sha256": "b" * 64,
        "responses": root,
        "source_report": root,
        "source_report_sha256": "c" * 64,
        "metadata_manifest": root,
        "metadata_manifest_sha256": "d" * 64,
        "metadata_dir": root,
        "command": "synthetic",
    }
    for output in (existing, tmp_path / "outside"):
        with pytest.raises(ValueError, match="absent output"):
            write_review_bundle(output=output, **common)
    assert not (tmp_path / "outside").exists()
    assert list(existing.iterdir()) == []
