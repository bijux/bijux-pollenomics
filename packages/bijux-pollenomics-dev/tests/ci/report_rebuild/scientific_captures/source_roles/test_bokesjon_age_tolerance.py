"""Only the Bokesjon decimal age tolerance may correspond to retained source."""

import os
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
    bokesjon_age_tolerance as subject,
)


def _source_bytes() -> tuple[bytes, bytes]:
    repository = Path(__file__).resolve().parents[7]
    old = subprocess.check_output(
        [
            "git",
            "--no-replace-objects",
            "show",
            "1cbf72ddb54ec4382b5834c2e7a3c505370c52d8:" + subject.SOURCE,
        ],
        cwd=repository,
    )
    return old, (repository / subject.SOURCE).read_bytes()


def test_reader_correspondence_requires_exact_historical_and_current_bytes() -> None:
    old, current = _source_bytes()
    assert subject.bokesjon_age_tolerance_matches(old, current)
    assert not subject.bokesjon_age_tolerance_matches(old + b"\n", current)
    assert not subject.bokesjon_age_tolerance_matches(old, current + b"\n")
    assert not subject.bokesjon_age_tolerance_matches(
        old,
        current.replace(b"Fraction(1, 20)", b"Fraction(1, 21)", 1),
    )
    assert not subject.bokesjon_age_tolerance_matches(old, old)


def test_actual_correspondence_dispatch_accepts_only_bound_optimizer_capture(
    tmp_path: Path,
) -> None:
    old, current = _source_bytes()
    root = tmp_path.resolve()
    current_file = root / subject.SOURCE
    current_file.parent.mkdir(parents=True)
    current_file.write_bytes(current)
    descriptor = SimpleNamespace(
        capture={"sha256": subject.CAPTURE_SHA256},
        members={subject.LOGICAL: subject.HISTORICAL},
        groups=[{"resolved_paths": [(subject.LOGICAL, subject.SOURCE)]}],
    )

    class Capsule:
        repository = root
        prefix = subject.CAPTURE
        detached = frozenset({subject.LOGICAL})

        def __init__(self) -> None:
            self.descriptor = descriptor

        def read_source(self, logical: str) -> bytes:
            assert logical == subject.LOGICAL
            return old

        def fresh(self) -> None:
            pass

    capsule: Any = Capsule()
    historical: Any = {"path": subject.SOURCE, **subject.HISTORICAL}
    result = validated_current_scientific_source(
        root, historical, subject.LOGICAL, capsule
    )
    assert result is not None
    assert result["classification"] == "bokesjon_age_and_source_capture"
    assert result["historical_native_execution_claimed"] is False
    assert result["decimal_boundary_behavior_equivalent"] is False
    assert result["chronology_identity_behavior_equivalent"] is False
    assert result["source_substitution_behavior_equivalent"] is False
    descriptor.capture["sha256"] = "0" * 64
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(root, historical, subject.LOGICAL, capsule)
    descriptor.capture["sha256"] = subject.CAPTURE_SHA256
    descriptor.groups[0]["resolved_paths"] = [(subject.LOGICAL, "unrelated.py")]
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(root, historical, subject.LOGICAL, capsule)
    descriptor.groups[0]["resolved_paths"] = [(subject.LOGICAL, subject.SOURCE)]
    current_file.write_bytes(current + b"\n")
    with pytest.raises(ReportRebuildError):
        validated_current_scientific_source(root, historical, subject.LOGICAL, capsule)
    # Unchanged historical bytes remain valid outside this capture role.
    descriptor.capture["sha256"] = "0" * 64
    current_file.write_bytes(old)
    assert (
        validated_current_scientific_source(root, historical, subject.LOGICAL, capsule)
        is None
    )


@pytest.mark.parametrize("mutation", ["grow", "replace"])
def test_dispatch_refuses_file_growth_or_replacement_during_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    old, current = _source_bytes()
    root = tmp_path.resolve()
    path = root / subject.SOURCE
    path.parent.mkdir(parents=True)
    path.write_bytes(current)
    descriptor = SimpleNamespace(
        capture={"sha256": subject.CAPTURE_SHA256},
        members={subject.LOGICAL: subject.HISTORICAL},
        groups=[{"resolved_paths": [(subject.LOGICAL, subject.SOURCE)]}],
    )
    capsule: Any = SimpleNamespace(
        repository=root,
        prefix=subject.CAPTURE,
        detached=frozenset({subject.LOGICAL}),
        descriptor=descriptor,
        read_source=lambda logical: old,
        fresh=lambda: None,
    )
    real_read = os.read
    requested: list[int] = []

    def mutate_read(fd: int, size: int) -> bytes:
        requested.append(size)
        result = real_read(fd, size)
        if len(requested) == 1:
            if mutation == "grow":
                with path.open("ab") as stream:
                    stream.write(b"x" * 32)
            else:
                replacement = path.with_suffix(".replacement")
                replacement.write_bytes(current)
                replacement.replace(path)
        return result

    monkeypatch.setattr(os, "read", mutate_read)
    with pytest.raises(ReportRebuildError):
        validated_current_scientific_source(
            root,
            {"path": subject.SOURCE, **subject.HISTORICAL},
            subject.LOGICAL,
            capsule,
        )
    assert sum(requested) <= subject._MAX_BYTES + 2
