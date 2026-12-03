"""The PPE map distinguishes retained nominal bytes from current presentation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.nordic_coupled import (
    nominal_publication_correspondence as correspondence,
)


def digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


@pytest.fixture
def example(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    repository = tmp_path / "repository"
    archive = tmp_path / "archive"
    old = b'{"reader": "old"}\n'
    current = b'{"reader": "new"}\n'
    historical = digest(old)
    receipt = json.dumps(
        {
            "input_evidence": {
                "nominal_publication": {
                    "path": "/original/nominal.json",
                    "sha256": historical,
                    "bytes": len(old),
                }
            }
        }
    ).encode()
    mappings = {
        "nominal.json": digest(current),
        "ppe-map.json": digest(receipt),
    }
    (repository / "reports").mkdir(parents=True)
    (repository / "reports/source-lock.json").write_text(
        json.dumps(
            {"schema_version": "research-report-source-lock.v2", "sources": mappings}
        )
    )
    (repository / "nominal.json").write_bytes(current)
    (repository / "ppe-map.json").write_bytes(receipt)
    obj = archive / "objects" / historical[:2] / historical
    obj.parent.mkdir(parents=True)
    obj.write_bytes(old)
    for key, value in {
        "NOMINAL_PATH": "nominal.json",
        "PPE_MAP_PATH": "ppe-map.json",
        "CURRENT_SHA256": digest(current),
        "RECEIPT_SHA256": digest(receipt),
        "HISTORICAL_SHA256": historical,
        "HISTORICAL_SIZE": len(old),
        "OLD_READER_BLOCK": b'"reader": "old"',
        "CURRENT_READER_BLOCK": b'"reader": "new"',
    }.items():
        monkeypatch.setattr(correspondence, key, value)
    return repository, archive


def test_exact_correspondence_does_not_claim_execution(
    example: tuple[Path, Path],
) -> None:
    result = correspondence.verify_nominal_publication_correspondence(*example)
    assert result["reader_content_verified"] is False
    assert result["historical_execution_verified"] is False
    assert result["scientific_acceptance_verified"] is False
    assert result["redistribution_rights_verified"] is False


@pytest.mark.parametrize("which", ["current", "receipt", "lock", "archive"])
def test_byte_or_lock_tampering_refuses(example: tuple[Path, Path], which: str) -> None:
    repository, archive = example
    paths = {
        "current": repository / "nominal.json",
        "receipt": repository / "ppe-map.json",
        "lock": repository / "reports/source-lock.json",
        "archive": next((archive / "objects").glob("*/*")),
    }
    path = paths[which]
    if which == "lock":
        lock = json.loads(path.read_text())
        lock["sources"]["nominal.json"] = "0" * 64
        path.write_text(json.dumps(lock))
    else:
        path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        correspondence.verify_nominal_publication_correspondence(repository, archive)


def test_coherently_relocked_current_substitution_still_refuses(
    example: tuple[Path, Path],
) -> None:
    repository, archive = example
    current = repository / "nominal.json"
    current.write_bytes(current.read_bytes() + b" ")
    lock_path = repository / "reports/source-lock.json"
    lock = json.loads(lock_path.read_text())
    lock["sources"]["nominal.json"] = digest(current.read_bytes())
    lock_path.write_text(json.dumps(lock))
    with pytest.raises(ValueError):
        correspondence.verify_nominal_publication_correspondence(repository, archive)


def test_missing_anchor_refuses_even_with_matching_whole_file_hashes(
    example: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(correspondence, "CURRENT_READER_BLOCK", b"not present")
    with pytest.raises(ValueError, match="correspondence"):
        correspondence.verify_nominal_publication_correspondence(*example)


def test_symlinked_archive_object_is_refused(example: tuple[Path, Path]) -> None:
    repository, archive = example
    obj = next((archive / "objects").glob("*/*"))
    real = obj.with_name("other")
    obj.rename(real)
    obj.symlink_to(real)
    with pytest.raises(ValueError, match="unsafe"):
        correspondence.verify_nominal_publication_correspondence(repository, archive)


def test_opt_in_command_reports_bounded_result(
    example: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    repository, archive = example
    correspondence.main(["--repository", str(repository), "--archive", str(archive)])
    result = json.loads(capsys.readouterr().out)
    assert result["changed_fields"] == ["public_reader.sha256", "public_reader.bytes"]
    assert result["reader_content_verified"] is False
    assert result["historical_execution_verified"] is False
    assert result["redistribution_rights_verified"] is False
    assert result["scientific_acceptance_verified"] is False
