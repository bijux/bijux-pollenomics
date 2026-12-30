"""Keep historical gate sources distinct from current XML refusal policy."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.author_optimizer_diagnostics import (
    _optimizer_projection_accounting,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    GATE_XML_SOURCE_IDENTITIES,
    _gate_xml_custody,
)

REPOSITORY = Path(__file__).resolve().parents[6]


@pytest.mark.parametrize(
    "suffix,fixture",
    [
        ("provenance/gates/validation.py", "gates-validation.py.txt"),
        ("provenance/release_evidence/recorded_gates.py", "recorded-gates.py.txt"),
    ],
)
def test_exact_gate_epochs_remain_distinct(suffix: str, fixture: str) -> None:
    name = "packages/bijux-pollenomics/src/bijux_pollenomics/" + suffix
    old = (Path(__file__).parent / "fixtures/gate-xml" / fixture).read_bytes()
    current = (REPOSITORY / name).read_bytes()
    old_bytes, old_sha, _ = GATE_XML_SOURCE_IDENTITIES[name]
    assert len(old) == old_bytes
    assert hashlib.sha256(old).hexdigest() == old_sha
    identity = {"path": name, "bytes": old_bytes, "sha256": old_sha}
    result = _gate_xml_custody(identity, old, current)
    assert result["historical_or_current_execution_equivalence_claimed"] is False
    assert result["current_browser_native_or_mathematical_equivalence_claimed"] is False
    accounting = _optimizer_projection_accounting([result], [])
    assert accounting["historical_only_projection_roles"] == [result]
    assert accounting["current_scientific_projection"] == 2071
    assert accounting["current_projection_byteequal_members"] == 2071
    with pytest.raises(ReportRebuildError):
        _gate_xml_custody(identity, old + b"\n", current)
    with pytest.raises(ReportRebuildError):
        _gate_xml_custody(identity, old, current + b"\n")
    with pytest.raises(ReportRebuildError):
        _gate_xml_custody(identity, old, bytes([current[0] ^ 1]) + current[1:])
