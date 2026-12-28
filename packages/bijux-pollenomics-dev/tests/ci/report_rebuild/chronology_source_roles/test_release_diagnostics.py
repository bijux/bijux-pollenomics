"""Authenticate the historical atlas source and current release diagnostic separately."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.retained_source.descriptor import (
    normalize_members,
)
from bijux_pollenomics_dev.ci.report_rebuild.retained_source.index import (
    validated_descriptor,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures import (
    sample_chronology_capture as capture,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.atlas_release_diagnostics import (
    RELEASE_DIAGNOSTIC_SOURCES,
    validated_atlas_release_diagnostic_source,
)

pytestmark = pytest.mark.generated_artifacts


@pytest.fixture(scope="module")
def actual_packet() -> tuple[Path, dict[str, Any], SourceCapsule]:
    """Open the real retained atlas capsule without executing its source."""
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "configs/ci/source-retention/index.json").is_file()
    )
    if not (root / ".git").is_dir():
        pytest.skip("The retained atlas capsule requires a physical Git clone")
    path = root / capture.CURRENT_CAPTURE_PATH
    packet = capture.read_object(path)
    capsule = validated_descriptor(
        root,
        path.parent.relative_to(root).as_posix(),
        normalize_members(packet["files"]),
    )
    return root, packet, capsule


@pytest.mark.parametrize("name", sorted(RELEASE_DIAGNOSTIC_SOURCES))
def test_real_members_preserve_historical_transport_and_refuse_changed_current_bytes(
    actual_packet: tuple[Path, dict[str, Any], SourceCapsule],
    monkeypatch: pytest.MonkeyPatch,
    name: str,
) -> None:
    root, packet, capsule = actual_packet
    logical = packet["source_members"][name]
    original = capsule.read_source(logical)
    expected = packet["source_footprint"][name]

    def verify() -> None:
        capture._validate_current_source(
            root,
            name,
            logical,
            original,
            expected,
            capsule.detached,
            source_buffer=capsule,
        )

    verify()
    role = validated_atlas_release_diagnostic_source(root, name, logical, capsule)
    assert role["current_execution_claimed"] is False
    assert role["historical_callable_execution_claimed"] is False
    assert role["numerical_equivalence_claimed"] is False

    read_bytes = Path.read_bytes

    def changed(path: Path) -> bytes:
        value = read_bytes(path)
        if path == root / name:
            return b"!" + value[1:]
        return value

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(
        ReportRebuildError, match="Current atlas release diagnostic bytes differ"
    ):
        verify()
