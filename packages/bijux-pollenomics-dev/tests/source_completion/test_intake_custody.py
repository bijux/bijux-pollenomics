from __future__ import annotations

import hashlib
from io import BufferedReader
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.intake_custody import (
    build_intake_custody_report,
)


def _write(path: Path, content: bytes) -> dict[str, object]:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def _json(path: Path, value: dict[str, object]) -> dict[str, object]:
    return _write(path, (json.dumps(value, sort_keys=True) + "\n").encode())


def _sources(tmp_path: Path) -> tuple[Path, Path]:
    repository = tmp_path / "repository"
    private = tmp_path / "private"
    _json(
        repository / "data/source_intake_contract.schema.json",
        {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "required": ["intake_id", "country_coverage", "decision"],
            "properties": {"intake_id": {"type": "string"}},
        },
    )
    receipts = []
    archives = []
    for name, disposition, archive_bytes in (
        ("OPENLAND-001", "pending", None),
        ("OPENLAND-002", "adapt", b"private modeled source"),
        ("ROOTSI-001", "review", b"private pollen candidates"),
    ):
        ident = f"EXT-2026-09-04-{name}"
        archive = None
        if archive_bytes is not None:
            relative = f"original/{name}.zip"
            archive = {
                "intake_id": ident,
                "relative_path": relative,
                **_write(private / relative, archive_bytes),
            }
            archives.append(archive)
        payload: dict[str, object] = {
            "intake_id": ident,
            "lifecycle_state": "pending_delivery" if archive is None else "quarantined",
            "delivery": {
                "materialization_status": "unavailable"
                if archive is None
                else "received",
                "sha256": None if archive is None else archive["sha256"],
                "byte_size": None if archive is None else archive["bytes"],
            },
            "decision": {"disposition": disposition, "public_release_allowed": False},
            "rights": {"status": "unknown"},
            "country_coverage": [
                {"country_code": country, "content_state": "not_admitted"}
                for country in ("SE", "DK", "NO", "FI")
            ],
        }
        path = f"{ident}.json"
        receipts.append(
            {
                "intake_id": ident,
                "path": path,
                **_json(private / "source-intakes/receipts" / path, payload),
            }
        )
    _json(
        private / "source-intakes/custody.json",
        {
            "schema_version": "source-intake-custody.v1",
            "receipts": receipts,
            "archives": archives,
        },
    )
    _json(
        private / "landclim/rootsi-workbooks/manifest.json",
        {"archive_sha256": archives[1]["sha256"]},
    )
    _json(
        repository / "docs/report/source-relations/openland-intake/report.json",
        {
            "source_archive": {"sha256": archives[0]["sha256"]},
            "independent_vegetation_benchmarks": 0,
            "rights": {"public_map_or_export_authorized": False},
        },
    )
    _json(
        repository / "docs/report/source-relations/rootsi-landclim-overlap/report.json",
        {"admission": {"sample_chronology_admitted": False}},
    )
    return repository, private


def test_original_bytes_do_not_upgrade_historical_rights(tmp_path: Path) -> None:
    repository, private = _sources(tmp_path)
    report = build_intake_custody_report(repository, private)
    assert report["verified_original_archives"] == 2
    assert report["country_claim_rows"] == 12
    assert report["scientific_admission"] == "not_established_by_custody"
    assert all(
        row["historical_public_release_allowed"] is False
        and row["scientific_admission_from_custody"] is False
        for row in report["historical_receipts"]
    )


def test_changed_archive_refuses_the_custody_report(tmp_path: Path) -> None:
    repository, private = _sources(tmp_path)
    (private / "original/ROOTSI-001.zip").write_bytes(b"changed")
    with pytest.raises(ValueError, match="identity changed"):
        build_intake_custody_report(repository, private)


def test_intake_contract_refuses_incompatible_receipts(tmp_path: Path) -> None:
    repository, private = _sources(tmp_path)
    _json(
        repository / "data/source_intake_contract.schema.json",
        {"type": "object", "properties": {"intake_id": {"const": "other"}}},
    )
    with pytest.raises(ValueError, match="Invalid intake receipt contract"):
        build_intake_custody_report(repository, private)


@pytest.mark.parametrize(
    "target", ["receipt", "receipt-directory", "archive", "directory"]
)
def test_custody_refuses_symlinks_even_within_private_root(
    tmp_path: Path, target: str
) -> None:
    repository, private = _sources(tmp_path)
    if target == "receipt":
        path = private / "source-intakes/receipts/EXT-2026-09-04-OPENLAND-002.json"
    elif target == "receipt-directory":
        path = private / "source-intakes/receipts"
    elif target == "archive":
        path = private / "original/OPENLAND-002.zip"
    else:
        path = private / "original"
    moved = path.with_name(path.name + "-actual")
    path.rename(moved)
    path.symlink_to(moved.name, target_is_directory=target.endswith("directory"))
    with pytest.raises(ValueError, match="intake evidence"):
        build_intake_custody_report(repository, private)


def test_receipt_parses_bytes_that_were_hashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository, private = _sources(tmp_path)
    receipt = private / "source-intakes/receipts/EXT-2026-09-04-OPENLAND-002.json"
    original_receipt = receipt.read_bytes()
    receipt_hash = hashlib.sha256(original_receipt).hexdigest()
    original_digest = hashlib.file_digest
    original_sha256 = hashlib.sha256
    replaced = False

    def replace_receipt() -> None:
        nonlocal replaced
        content = json.loads(original_receipt)
        content["decision"]["disposition"] = "altered"
        receipt.write_text(json.dumps(content))
        replaced = True

    def replace_after_hash(stream: BufferedReader, algorithm: str) -> object:
        result = original_digest(stream, algorithm)
        if Path(stream.name) == receipt:
            replace_receipt()
        return result

    class ReplacingDigest:
        def __init__(self) -> None:
            self.digest = original_sha256()

        def update(self, content: bytes) -> None:
            self.digest.update(content)

        def hexdigest(self) -> str:
            result = self.digest.hexdigest()
            if result == receipt_hash:
                replace_receipt()
            return result

    monkeypatch.setattr(hashlib, "file_digest", replace_after_hash)
    monkeypatch.setattr(
        hashlib,
        "sha256",
        lambda *args: original_sha256(*args) if args else ReplacingDigest(),
    )
    report = build_intake_custody_report(repository, private)
    assert replaced
    row = next(
        r
        for r in report["historical_receipts"]
        if r["intake_id"].endswith("OPENLAND-002")
    )
    assert row["historical_disposition"] == "adapt"


@pytest.mark.parametrize("replacement", ["symlink", "directory"])
def test_replaced_private_root_refuses_during_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replacement: str
) -> None:
    repository, private = _sources(tmp_path)
    original_open = os.open
    root_opens = 0

    def replace_root(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        nonlocal root_opens
        if path == private.resolve() and flags & os.O_DIRECTORY:
            root_opens += 1
            if root_opens == 2:
                moved = private.with_name("private-moved")
                private.rename(moved)
                if replacement == "symlink":
                    private.symlink_to(moved.name, target_is_directory=True)
                else:
                    private.mkdir()
        return original_open(path, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(os, "open", replace_root)
    with pytest.raises(ValueError, match="intake evidence"):
        build_intake_custody_report(repository, private)
    assert root_opens == 2
