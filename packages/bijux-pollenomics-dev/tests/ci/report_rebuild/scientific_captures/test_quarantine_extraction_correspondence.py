"""Preserve historical intake custody while identifying the reviewed correction."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    INTAKE_INSPECTION_SOURCE,
    INTAKE_SOURCE,
    _intake_guard_correspondence,
    _intake_inspection_correspondence,
)

REPOSITORY = Path(__file__).resolve().parents[6]
FIXTURES = Path(__file__).with_name("fixtures") / "quarantine"


def _fixture(name: str, size: int, digest: str) -> bytes:
    """Use independently retained first-party source bytes from their Git epochs."""
    payload = (FIXTURES / name).read_bytes()
    assert len(payload) == size
    assert hashlib.sha256(payload).hexdigest() == digest
    return payload


def test_historical_and_corrected_intake_roles_are_distinct() -> None:
    # Historical extraction at e8a565ee, then its reviewed ancestor guard at e4151c0d.
    old = _fixture(
        "historical-extraction.py.txt",
        4342,
        "571cf20de71449b2d0c878418b5d14a99cbcc5ded021b2973a5c859eac71474b",
    )
    previous = _fixture(
        "ancestor-guard-extraction.py.txt",
        4447,
        "f08bd032ea96854d814e8ef9ca6cbd449a5c72b9a7c47dee7ac3e70b9321a036",
    )
    current = (REPOSITORY / INTAKE_SOURCE).read_bytes()
    identity = {
        "path": INTAKE_SOURCE,
        "bytes": len(old),
        "sha256": hashlib.sha256(old).hexdigest(),
    }
    assert _intake_guard_correspondence(identity, old, previous)["classification"] == (
        "finite_extraction_ancestor_refusal"
    )
    corrected = _intake_guard_correspondence(identity, old, current)
    assert corrected["classification"] == "finite_extraction_staging_recovery"
    assert corrected["current_extraction_or_native_execution_claimed"] is False
    with pytest.raises(ReportRebuildError):
        _intake_guard_correspondence(identity, old, current + b"\n")
    with pytest.raises(ReportRebuildError):
        _intake_guard_correspondence(identity, old + b"\n", current)


def test_inspection_correspondence_preserves_exact_historical_bytes() -> None:
    # The b25a4091 source equals the optimizer capture's recorded inspection bytes.
    old = _fixture(
        "historical-inspection.py.txt",
        7589,
        "2312fde1be76c65f5b3ef3ba045739e84c9324783157c3466a0474335e46481a",
    )
    identity = {
        "path": INTAKE_INSPECTION_SOURCE,
        "bytes": len(old),
        "sha256": hashlib.sha256(old).hexdigest(),
    }
    current = (REPOSITORY / INTAKE_INSPECTION_SOURCE).read_bytes()
    result = _intake_inspection_correspondence(identity, old, current)
    assert result["classification"] == "finite_extraction_empty_path_refusal"
    assert result["current_extraction_or_native_execution_claimed"] is False
    with pytest.raises(ReportRebuildError):
        _intake_inspection_correspondence(identity, old, current + b"\n")
    with pytest.raises(ReportRebuildError):
        _intake_inspection_correspondence(identity, old + b"\n", current)
