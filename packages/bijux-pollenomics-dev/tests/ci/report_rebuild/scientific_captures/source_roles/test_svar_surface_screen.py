"""Bind historical captured registry code and both current selection actors."""

from hashlib import sha256
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import (
    JsonObject,
    ReportRebuildError,
)
from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.sample_chronology_capture import (
    _validate_current_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.svar_surface_screen import (
    SVAR_CANDIDATE_SOURCE,
    SVAR_SURFACE_SOURCE,
)

ROOT = Path(__file__).resolve().parents[7]
RETAINED_REVISION = "1286cd6b74e3cbe87a2cc94851a11cc8f941375c"
LOGICAL = f"source/{SVAR_CANDIDATE_SOURCE}"


@pytest.fixture
def capture(tmp_path: Path) -> tuple[SimpleNamespace, JsonObject, bytes]:
    result = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "show",
            f"{RETAINED_REVISION}:{SVAR_CANDIDATE_SOURCE}",
        ],
        capture_output=True,
        check=False,
    )
    if result.returncode:
        pytest.skip("Original actor Git bytes are unavailable in this checkout")
    original = result.stdout
    historical = {"bytes": len(original), "sha256": sha256(original).hexdigest()}
    for name in (SVAR_CANDIDATE_SOURCE, SVAR_SURFACE_SOURCE):
        current = tmp_path / name
        current.parent.mkdir(parents=True, exist_ok=True)
        current.write_bytes((ROOT / name).read_bytes())
    capsule = SimpleNamespace(
        repository=tmp_path,
        detached=frozenset({LOGICAL}),
        descriptor=SimpleNamespace(
            members={LOGICAL: historical},
            groups=[{"resolved_paths": [(LOGICAL, SVAR_CANDIDATE_SOURCE)]}],
        ),
        fresh=lambda: None,
        read_source=lambda member: original if member == LOGICAL else b"",
    )
    return capsule, {"path": SVAR_CANDIDATE_SOURCE, **historical}, original


def test_capture_readers_keep_the_separate_svar_source_roles(
    tmp_path: Path, capture: tuple[SimpleNamespace, JsonObject, bytes]
) -> None:
    capsule, historical, original = capture
    typed = cast(SourceCapsule, capsule)
    role = validated_current_scientific_source(tmp_path, historical, LOGICAL, typed)
    assert role is not None
    assert role["classification"] == "historical_svar_candidate_actor"
    assert role["current_execution_claimed"] is False
    assert role["selection_equivalence_claimed"] is False
    _validate_current_source(
        tmp_path,
        SVAR_CANDIDATE_SOURCE,
        LOGICAL,
        original,
        sha256(original).hexdigest(),
        capsule.detached,
        source_buffer=typed,
    )


def test_explicit_optimizer_input_alias_keeps_its_historical_owner(
    tmp_path: Path, capture: tuple[SimpleNamespace, JsonObject, bytes]
) -> None:
    capsule, historical, original = capture
    alias = (
        f"executions/optimizer-diagnostics/first-party-inputs/{SVAR_CANDIDATE_SOURCE}"
    )
    capsule.descriptor.members[alias] = capsule.descriptor.members.pop(LOGICAL)
    capsule.descriptor.groups[0]["resolved_paths"] = [(alias, SVAR_CANDIDATE_SOURCE)]
    capsule.detached = frozenset({alias})
    capsule.read_source = lambda member: original if member == alias else b""
    role = validated_current_scientific_source(
        tmp_path, historical, alias, cast(SourceCapsule, capsule)
    )
    assert role is not None and role["historical"] == capsule.descriptor.members[alias]


@pytest.mark.parametrize(
    "changed", [SVAR_CANDIDATE_SOURCE, SVAR_SURFACE_SOURCE, "wrong owner"]
)
def test_svar_surface_role_refuses_drift_in_either_actor_or_historical_ownership(
    tmp_path: Path, capture: tuple[SimpleNamespace, JsonObject, bytes], changed: str
) -> None:
    capsule, historical, _ = capture
    if changed == "wrong owner":
        capsule.descriptor.groups[0]["resolved_paths"] = [(LOGICAL, "unrelated.py")]
    else:
        path = tmp_path / changed
        path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ReportRebuildError, match="SVAR"):
        validated_current_scientific_source(
            tmp_path, historical, LOGICAL, cast(SourceCapsule, capsule)
        )
