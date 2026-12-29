"""Keep the six score-envelope sources inside the two retained inventory lanes."""

from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    pollen_score_envelopes as role,
)


@pytest.mark.parametrize("prefix", list(role._CONTEXTS))
@pytest.mark.parametrize("assimilation", [False, True])
def test_exact_score_envelope_sources_have_only_historical_transport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, prefix: str, assimilation: bool
) -> None:
    """Bind both actual lane shapes, including the separate assimilation epoch."""
    repository = tmp_path.resolve()
    name = role._ROOT + (
        "experiments/assimilation.py"
        if assimilation
        else "experiments/reading/scores.py"
    )
    capture, lane, assimilation_revision = role._CONTEXTS[prefix]
    historical = b"historical score product route\n"
    current = b"current score product route\n"
    older = {"bytes": len(historical), "sha256": hashlib.sha256(historical).hexdigest()}
    newer = {"bytes": len(current), "sha256": hashlib.sha256(current).hexdigest()}
    monkeypatch.setitem(
        role._SOURCE_IDENTITIES,
        name,
        (older["bytes"], older["sha256"], newer["bytes"], newer["sha256"]),
    )
    logical = f"executions/{lane}/first-party-inputs/{name}"
    epoch = role._ASSIMILATION_EPOCH if assimilation else role._SOURCE_EPOCH
    revision = assimilation_revision if assimilation else role._SOURCE_EPOCH
    path = repository / name
    path.parent.mkdir(parents=True)
    path.write_bytes(current)
    owner = {
        "historical_source_commit": epoch,
        "source_revision": revision,
        "resolved_paths": [(logical, name)],
    }
    capsule = SimpleNamespace(
        capture={"sha256": capture},
        members={logical: older},
        groups=[owner],
    )
    buffer = cast(
        SourceCapsule,
        SimpleNamespace(
            repository=repository,
            prefix=prefix,
            detached={logical},
            descriptor=capsule,
            read_source=lambda _member: historical,
            fresh=lambda: None,
        ),
    )
    row = {"path": name, **older}
    result = role.validated_pollen_score_envelope_source(
        repository, row, logical, buffer
    )
    assert result["classification"] == "pollen_score_envelope_historical_transport"
    assert result["original"] == older and result["current"] == newer
    assert result["current_execution_claimed"] is False
    with pytest.raises(ReportRebuildError, match="Historical"):
        role.validated_pollen_score_envelope_source(
            repository, row, logical.replace(f"/{lane}/", "/other/"), buffer
        )
    capsule.capture["sha256"] = "0" * 64
    with pytest.raises(ReportRebuildError, match="Historical"):
        role.validated_pollen_score_envelope_source(repository, row, logical, buffer)
    capsule.capture["sha256"] = capture
    owner["source_revision"] = "0" * 40
    with pytest.raises(ReportRebuildError, match="Historical"):
        role.validated_pollen_score_envelope_source(repository, row, logical, buffer)
    owner["source_revision"] = revision
    path.write_bytes(b"X" + current[1:])
    with pytest.raises(ReportRebuildError, match="Current"):
        role.validated_pollen_score_envelope_source(repository, row, logical, buffer)
