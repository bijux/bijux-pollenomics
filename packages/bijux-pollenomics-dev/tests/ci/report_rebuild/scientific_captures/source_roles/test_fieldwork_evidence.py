"""Check every affected fieldwork actor in both consuming custody roles."""

from hashlib import sha256
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.sample_chronology_capture import (
    _validate_current_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.fieldwork_evidence import (
    FIELDWORK_EVIDENCE_SOURCES,
)

ROOT = Path(__file__).resolve().parents[7]
ORIGINAL_REVISION = "1286cd6b74e3cbe87a2cc94851a11cc8f941375c"


@pytest.mark.parametrize("path", sorted(FIELDWORK_EVIDENCE_SOURCES))
def test_fieldwork_sources_keep_original_and_current_actors_separate(
    tmp_path: Path, path: str
) -> None:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{ORIGINAL_REVISION}:{path}"],
        capture_output=True,
        check=False,
    )
    if result.returncode:
        pytest.skip("Historical source revision is unavailable in this checkout")
    old = result.stdout
    identity = {"bytes": len(old), "sha256": sha256(old).hexdigest()}
    historical = {"path": path, **identity}
    current = tmp_path / path
    current.parent.mkdir(parents=True, exist_ok=True)
    current.write_bytes((ROOT / path).read_bytes())
    atlas = "source/" + path
    optimizer = "executions/optimizer-diagnostics/first-party-inputs/" + path
    capsule = cast(
        SourceCapsule,
        SimpleNamespace(
            repository=tmp_path,
            detached=frozenset({atlas, optimizer}),
            descriptor=SimpleNamespace(
                members={atlas: identity, optimizer: identity},
                groups=({"resolved_paths": [(atlas, path), (optimizer, path)]},),
            ),
            fresh=lambda: None,
            read_source=lambda key: old if key in {atlas, optimizer} else b"",
        ),
    )
    role = validated_current_scientific_source(tmp_path, historical, optimizer, capsule)
    assert role is not None
    assert role["historical"] == identity
    assert role["current_execution_claimed"] is False
    assert role["score_equivalence_claimed"] is False
    _validate_current_source(
        tmp_path,
        path,
        atlas,
        old,
        sha256(old).hexdigest(),
        capsule.detached,
        source_buffer=capsule,
    )
    current.write_bytes(current.read_bytes() + b"\n")
    with pytest.raises(
        ReportRebuildError, match="Current fieldwork evidence actor differs"
    ):
        validated_current_scientific_source(tmp_path, historical, optimizer, capsule)
