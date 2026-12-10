"""The writer correspondence is restricted to its retained capture members."""

from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    multisite_bootstrap_writer as subject,
)


def _source_bytes() -> tuple[bytes, bytes]:
    repository = Path(__file__).resolve().parents[7]
    original = subprocess.check_output(
        ["git", "show", "b9cb14ea73b93bf5a7eaee54eeeda85f92321991:" + subject.SOURCE],
        cwd=repository,
    )
    return original, (repository / subject.SOURCE).read_bytes()


def test_exact_inverse_rejects_unrelated_writer_edits() -> None:
    original, current = _source_bytes()
    assert subject.multisite_bootstrap_writer_matches(original, current)
    assert not subject.multisite_bootstrap_writer_matches(original, current + b"\n")
    assert not subject.multisite_bootstrap_writer_matches(
        original, current.replace(b'index_label="bin_id"', b'index_label="bad_id"', 1)
    )
    assert not subject.multisite_bootstrap_writer_matches(original + b"\n", current)


@pytest.mark.parametrize("prefix", list(subject.CAPTURES))
def test_each_capture_requires_all_exact_aliases_and_binding(
    tmp_path: Path, prefix: str
) -> None:
    original, current = _source_bytes()
    root = tmp_path.resolve()
    path = root / subject.SOURCE
    path.parent.mkdir(parents=True)
    path.write_bytes(current)
    capture, lanes = subject.CAPTURES[prefix]
    aliases = [
        f"executions/{lane}/first-party-inputs/{subject.SOURCE}" for lane in lanes
    ]
    descriptor = SimpleNamespace(
        capture={"sha256": capture},
        members=dict.fromkeys(aliases, subject.HISTORICAL),
        groups=[{"resolved_paths": [(alias, subject.SOURCE) for alias in aliases]}],
    )
    capsule: Any = SimpleNamespace(
        repository=root,
        prefix=prefix,
        detached=frozenset(aliases),
        descriptor=descriptor,
        read_source=lambda _name: original,
        fresh=lambda: None,
    )
    historical: Any = {"path": subject.SOURCE, **subject.HISTORICAL}
    result = validated_current_scientific_source(root, historical, aliases[0], capsule)
    assert result is not None
    assert result["classification"] == "multisite_bootstrap_writer_binding"
    assert result["historical_native_execution_claimed"] is False
    assert result["bootstrap_publication_behavior_equivalent"] is False
    assert result["draw_mutation_behavior_equivalent"] is False
    descriptor.capture["sha256"] = "0" * 64
    with pytest.raises(ReportRebuildError, match="capture binding"):
        validated_current_scientific_source(root, historical, aliases[0], capsule)
    descriptor.capture["sha256"] = capture
    descriptor.members[aliases[-1]] = {"bytes": 0, "sha256": "0" * 64}
    with pytest.raises(ReportRebuildError, match="capture binding"):
        validated_current_scientific_source(root, historical, aliases[0], capsule)
    descriptor.members[aliases[-1]] = subject.HISTORICAL
    capsule.read_source = lambda alias: (
        original + b"changed" if alias == aliases[-1] else original
    )
    with pytest.raises(ReportRebuildError):
        validated_current_scientific_source(root, historical, aliases[0], capsule)
    capsule.read_source = lambda _alias: original
    path.write_bytes(
        current.replace(b'index_label="bin_id"', b'index_label="bad_id"', 1)
    )
    with pytest.raises(ReportRebuildError, match="differs beyond"):
        validated_current_scientific_source(root, historical, aliases[0], capsule)
