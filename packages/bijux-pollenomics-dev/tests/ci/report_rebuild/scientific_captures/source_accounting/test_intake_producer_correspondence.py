"""Keep the captured intake producer distinct from its maintained successor."""

import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_accounting import (
    current_audit,
)


def test_intake_source_identities_remain_separately_authenticated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, new = b"captured producer", b"maintained producer"
    monkeypatch.setattr(
        current_audit, "CAPTURED_INTAKE_SHA256", hashlib.sha256(old).hexdigest()
    )
    monkeypatch.setattr(
        current_audit, "MAINTAINED_INTAKE_SHA256", hashlib.sha256(new).hexdigest()
    )
    source = tmp_path / current_audit.INTAKE_PRODUCER
    source.parent.mkdir(parents=True)
    source.write_bytes(new)
    captured = {"sha256": hashlib.sha256(old).hexdigest(), "bytes": len(old)}
    current_audit.validate_producer_source(
        tmp_path, current_audit.INTAKE_PRODUCER, captured, old
    )
    with pytest.raises(ReportRebuildError):
        current_audit.validate_producer_source(
            tmp_path, current_audit.INTAKE_PRODUCER, captured, old + b"changed"
        )
    source.write_bytes(new + b"changed")
    with pytest.raises(ReportRebuildError):
        current_audit.validate_producer_source(
            tmp_path, current_audit.INTAKE_PRODUCER, captured, old
        )


def test_other_producers_still_require_identical_current_bytes(tmp_path: Path) -> None:
    source = tmp_path / "producer.py"
    source.write_bytes(b"current")
    old = b"historical"
    captured = {"sha256": hashlib.sha256(old).hexdigest(), "bytes": len(old)}
    with pytest.raises(ReportRebuildError):
        current_audit.validate_producer_source(tmp_path, "producer.py", captured, old)
