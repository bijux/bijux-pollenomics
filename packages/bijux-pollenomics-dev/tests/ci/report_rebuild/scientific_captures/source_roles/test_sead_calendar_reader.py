"""Restrict historical SEAD reader adoption to its pinned source bytes."""

import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures import (
    sample_chronology_capture as chronology,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.sead_calendar_reader import (
    historical_calendar_reader_matches,
)

_READER = (
    "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/"
    "materialization/sead/reading.py"
)
_NEW = b"        raw, expected_identity=expected_identity, historical_calendar_replay=True\n"
_OLD = b"        raw, expected_identity=expected_identity\n"


def test_only_exact_historical_reader_extension_is_admitted(tmp_path: Path) -> None:
    """Bind the transform to the actual captured reader and refuse byte drift."""
    repository = Path(__file__).resolve().parents[7]
    current = (repository / _READER).read_bytes()
    assert current.count(_NEW) == 1
    old = current.replace(_NEW, _OLD, 1)
    assert historical_calendar_reader_matches(_READER, old, current)
    assert not historical_calendar_reader_matches(_READER + "x", old, current)
    assert not historical_calendar_reader_matches(_READER, old + b"\n", current)
    assert not historical_calendar_reader_matches(_READER, old, current + b"\n")
    assert not historical_calendar_reader_matches(
        _READER, old, current.replace(b"replay=True", b"replay=False")
    )
    target = tmp_path / _READER
    target.parent.mkdir(parents=True)
    target.write_bytes(current)
    digest = hashlib.sha256(old).hexdigest()
    logical = "source/" + _READER
    chronology._validate_current_source(
        tmp_path, _READER, logical, old, digest, frozenset({logical})
    )
    with pytest.raises(ReportRebuildError):
        chronology._validate_current_source(
            tmp_path, _READER, logical, old, digest, frozenset()
        )
    with pytest.raises(ReportRebuildError):
        chronology._validate_current_source(
            tmp_path, _READER, "wrong", old, digest, frozenset({"wrong"})
        )
    target.write_bytes(current + b"\n")
    with pytest.raises(ReportRebuildError):
        chronology._validate_current_source(
            tmp_path, _READER, logical, old, digest, frozenset({logical})
        )
