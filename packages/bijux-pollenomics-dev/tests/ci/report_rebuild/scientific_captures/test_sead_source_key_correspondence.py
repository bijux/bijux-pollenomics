"""Bind empty-cohort validation to distinct retained and current source bytes."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    SEAD_SOURCE_KEY_VALIDATION_SOURCE,
    _sead_source_key_validation_correspondence,
)

REPOSITORY = Path(__file__).resolve().parents[6]


def test_source_key_validation_correspondence_uses_exact_separate_epochs() -> None:
    # This fixture is the source member in the retained optimizer capture.
    old = (
        Path(__file__).parent / "fixtures/sead/source-key-validation.py.txt"
    ).read_bytes()
    assert len(old) == 20897
    assert hashlib.sha256(old).hexdigest() == (
        "ff6af6864bf8c59fd8d74be3e433b603f0c7f7dbd6b7062290e61a3051d108f8"
    )
    identity = {
        "path": SEAD_SOURCE_KEY_VALIDATION_SOURCE,
        "bytes": len(old),
        "sha256": hashlib.sha256(old).hexdigest(),
    }
    current = (REPOSITORY / SEAD_SOURCE_KEY_VALIDATION_SOURCE).read_bytes()
    result = _sead_source_key_validation_correspondence(identity, old, current)
    assert result["classification"] == "sead_empty_cohort_validation"
    assert result["current_or_historical_execution_equivalence_claimed"] is False
    with pytest.raises(ReportRebuildError):
        _sead_source_key_validation_correspondence(identity, old + b"\n", current)
    with pytest.raises(ReportRebuildError):
        _sead_source_key_validation_correspondence(identity, old, current + b"\n")
