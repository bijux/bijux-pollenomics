"""Authenticate retained atlas and optimizer sources separately from release diagnostics."""

from __future__ import annotations

from dataclasses import replace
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
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.atlas_source_views import (
    read_object,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.release_diagnostics import (
    ATLAS_RELEASE_DIAGNOSTIC_SOURCES,
    RELEASE_DIAGNOSTIC_SOURCES,
    validated_release_diagnostic_source,
)

pytestmark = pytest.mark.generated_artifacts
_OPTIMIZER = "data/method-certification/author-optimizer-diagnostic-source-capture"


@pytest.fixture(scope="module", params=("atlas", "optimizer"))
def actual_packet(
    request: pytest.FixtureRequest,
) -> tuple[Path, dict[str, Any], SourceCapsule, bool]:
    """Open a real retained capsule without executing captured source."""
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "configs/ci/source-retention/index.json").is_file()
    )
    if not (root / ".git").is_dir():
        pytest.skip("Retained member validation requires a physical Git clone")
    atlas = request.param == "atlas"
    path = root / (
        capture.CURRENT_CAPTURE_PATH if atlas else f"{_OPTIMIZER}/capture.json"
    )
    packet = read_object(path)
    capsule = validated_descriptor(
        root,
        path.parent.relative_to(root).as_posix(),
        normalize_members(packet["files" if atlas else "members"]),
    )
    return root, packet, capsule, atlas


@pytest.mark.parametrize("name", sorted(RELEASE_DIAGNOSTIC_SOURCES))
def test_real_diagnostic_members_refuse_changed_current_source_or_unrelated_packet(
    actual_packet: tuple[Path, dict[str, Any], SourceCapsule, bool],
    monkeypatch: pytest.MonkeyPatch,
    name: str,
) -> None:
    root, packet, capsule, atlas = actual_packet
    if atlas:
        if name not in ATLAS_RELEASE_DIAGNOSTIC_SOURCES:
            with pytest.raises(
                ReportRebuildError,
                match="Unlisted release diagnostic source or retained packet",
            ):
                validated_release_diagnostic_source(
                    root, name, "source/" + name, capsule
                )
            return
        logical = packet["source_members"][name]
        original = capsule.read_source(logical)
        historical = {
            "path": name,
            "sha256": packet["source_footprint"][name],
            "bytes": len(original),
        }
    else:
        logical = f"executions/optimizer-diagnostics/first-party-inputs/{name}"
        historical = next(
            row
            for row in packet["current_scientific_source_projection"]
            if row["path"] == name
        )
        original = capsule.read_source(logical)

    def verify() -> None:
        if atlas:
            capture._validate_current_source(
                root,
                name,
                logical,
                original,
                historical["sha256"],
                capsule.detached,
                source_buffer=capsule,
            )
        else:
            assert (
                validated_current_scientific_source(root, historical, logical, capsule)
                is not None
            )

    verify()
    role = validated_release_diagnostic_source(root, name, logical, capsule)
    if atlas:
        assert (
            role["historical_source_epoch"]
            == "63fe7e57c597d6a0a0b8b80befa8331950b231cd"
        )
        assert (
            role["retained_source_revision"]
            == "1286cd6b74e3cbe87a2cc94851a11cc8f941375c"
        )
    else:
        governance_group = name.removeprefix(
            "packages/bijux-pollenomics/src/bijux_pollenomics/"
        ) in {
            "governance/release_readiness.py",
            "governance/repository_truth/portfolio.py",
            "governance/repository_truth/release/extensibility.py",
        }
        expected_epoch = (
            "484fd110a3a0785c264a26a4d84bcccf12a8439e"
            if governance_group
            else "f5ab77edcd3affee65723074d21b83161b4bf542"
        )
        assert (
            role["historical_source_epoch"]
            == role["retained_source_revision"]
            == expected_epoch
        )
    assert role["current_execution_claimed"] is False
    assert role["historical_callable_execution_claimed"] is False
    assert role["numerical_equivalence_claimed"] is False
    with pytest.raises(
        ReportRebuildError,
        match="Unlisted release diagnostic source or retained packet",
    ):
        validated_release_diagnostic_source(
            root, name, logical, replace(capsule, prefix="data/unrelated")
        )

    read_bytes = Path.read_bytes

    def changed(path: Path) -> bytes:
        value = read_bytes(path)
        if path == root / name:
            return b"!" + value[1:]
        return value

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(
        ReportRebuildError, match="Current release diagnostic bytes differ"
    ):
        verify()
