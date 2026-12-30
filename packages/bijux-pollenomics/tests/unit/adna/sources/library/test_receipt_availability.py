"""Historical receipts do not establish current source-payload availability."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics.adna.sources.library import (
    build_project_source_bundles,
    build_source_artifact_index,
    build_source_storage_audit,
    invalidate_source_library_caches,
)
from bijux_pollenomics.adna.workflow.source_artifacts import (
    refresh_source_artifact_receipt,
    write_source_artifact_bytes,
)


@pytest.mark.parametrize("compressed", [True, False])
def test_paper_receipt_remains_but_missing_payload_is_not_current_support(
    tmp_path: Path,
    compressed: bool,
) -> None:
    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/10.1038-s41562-021-01083-y/article.html"
    )
    stored = write_source_artifact_bytes(
        logical, b"<html>source</html>", compress_html=compressed
    )
    receipt = logical.with_suffix(".html.metadata.json")
    receipt.write_text(
        json.dumps(
            {
                "source_url": "https://example.org/paper",
                "artifact_kind": "article_html",
                "content_type": "text/html",
            }
        )
    )
    refresh_source_artifact_receipt(logical, output_root=output_root)
    preserved_receipt = receipt.read_bytes()
    captured = stored.read_bytes()

    def check(present: bool) -> None:
        invalidate_source_library_caches()
        artifact = next(
            a
            for a in build_source_artifact_index(output_root)
            if a.local_path.endswith("papers/10.1038-s41562-021-01083-y/article.html")
        )
        audit = build_source_storage_audit(output_root)
        bundle = next(
            b
            for b in build_project_source_bundles(output_root)
            if b.project_accession == "PRJEB41594"
        )
        assert artifact.fetch_status == ("archived" if present else "missing")
        assert (artifact.byte_size is not None) == present
        assert (artifact.storage_byte_size is not None) == present
        assert (artifact.storage_path is not None) == present
        assert ("missing_local_paper_evidence" in bundle.blockers) is not present
        assert (
            any(row["local_path"] == artifact.local_path for row in audit["rows"])
            is present
        )
        assert receipt.read_bytes() == preserved_receipt

    check(True)
    stored.unlink()
    check(False)
    stored.write_bytes(captured)
    check(True)


@pytest.mark.parametrize("compressed", [True, False])
def test_archive_receipt_alone_is_not_counted_by_storage_audit(
    tmp_path: Path,
    compressed: bool,
) -> None:
    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/projects/PRJEB41594/archive_metadata.html"
    )
    stored = write_source_artifact_bytes(
        logical, b"<html>archive</html>", compress_html=compressed
    )
    receipt = logical.with_suffix(".html.metadata.json")
    receipt.write_text(
        json.dumps(
            {"source_url": "https://example.org/archive", "content_type": "text/html"}
        )
    )
    refresh_source_artifact_receipt(logical, output_root=output_root)
    receipt_bytes, content = receipt.read_bytes(), stored.read_bytes()

    def check(present: bool) -> None:
        invalidate_source_library_caches()
        artifact = next(
            a
            for a in build_source_artifact_index(output_root)
            if a.local_path.endswith("projects/PRJEB41594/archive_metadata.html")
        )
        audit = build_source_storage_audit(output_root)
        assert artifact.fetch_status == ("archived" if present else "missing")
        assert (artifact.byte_size is not None) == present
        assert (artifact.storage_byte_size is not None) == present
        assert (artifact.storage_path is not None) == present
        assert (
            any(row["local_path"] == artifact.local_path for row in audit["rows"])
            is present
        )
        assert receipt.read_bytes() == receipt_bytes

    check(True)
    stored.unlink()
    check(False)
    stored.write_bytes(content)
    check(True)


@pytest.mark.parametrize(
    ("relative_path", "metadata"),
    [
        ("projects/SRP073444/ena_run_samples.tsv", {}),
        (
            "papers/extra/supplementary/unique-table.tsv",
            {"paper_doi": "10.1234/example", "artifact_kind": "supplementary_table"},
        ),
    ],
)
def test_other_receipt_paths_do_not_publish_missing_byte_counts(
    tmp_path: Path, relative_path: str, metadata: dict[str, str]
) -> None:
    output_root = tmp_path / "data"
    logical = output_root / "adna/governance/source_library" / relative_path
    stored = write_source_artifact_bytes(logical, b"header\nvalue\n")
    receipt = logical.with_suffix(logical.suffix + ".metadata.json")
    receipt.write_text(json.dumps(metadata))
    refresh_source_artifact_receipt(logical, output_root=output_root)
    original = receipt.read_bytes()
    captured = stored.read_bytes()

    def check(present: bool) -> None:
        invalidate_source_library_caches()
        artifact = next(
            a
            for a in build_source_artifact_index(output_root)
            if a.local_path.endswith(relative_path)
        )
        assert artifact.fetch_status == ("archived" if present else "missing")
        assert (artifact.byte_size is not None) == present
        assert (artifact.storage_byte_size is not None) == present
        assert (artifact.storage_path is not None) == present
        assert receipt.read_bytes() == original

    check(True)
    stored.unlink()
    check(False)
    stored.write_bytes(captured)
    check(True)


def test_storage_audit_distinguishes_zero_storage_bytes_from_unknown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace

    from bijux_pollenomics.adna.sources.library import storage

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/projects/PRJEB41594/archive_metadata.html"
    )
    write_source_artifact_bytes(logical, b"known content")
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith("projects/PRJEB41594/archive_metadata.html")
    )

    def audit(size: int | None) -> dict[str, object]:
        monkeypatch.setattr(
            storage,
            "build_source_artifact_index",
            lambda _: (replace(artifact, byte_size=13, storage_byte_size=size),),
        )
        return storage.build_source_storage_audit(output_root)

    assert audit(0)["archived_storage_byte_count"] == 0
    assert audit(0)["html_storage_byte_count"] == 0
    assert audit(None)["archived_storage_byte_count"] == 13
    assert audit(None)["html_storage_byte_count"] == 13


def test_public_consumers_observe_payload_replacement_and_refuse_corruption(
    tmp_path: Path,
) -> None:
    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/10.1038-s41562-021-01083-y/article.html"
    )
    stored = write_source_artifact_bytes(logical, b"<html>source</html>")
    receipt = logical.with_suffix(".html.metadata.json")
    receipt.write_text("{}")
    refresh_source_artifact_receipt(logical, output_root=output_root)
    original = stored.read_bytes()

    def check(present: bool, identity: str) -> None:
        invalidate_source_library_caches()
        artifact = next(
            a
            for a in build_source_artifact_index(output_root)
            if a.local_path.endswith("papers/10.1038-s41562-021-01083-y/article.html")
        )
        bundle = next(
            b
            for b in build_project_source_bundles(output_root)
            if b.project_accession == "PRJEB41594"
        )
        assert artifact.fetch_status == (
            "unreadable"
            if identity == "unreadable"
            else "archived"
            if present
            else "missing"
        )
        assert (artifact.storage_path is not None) == present
        assert artifact.identity_status == identity
        usable = present and identity not in {"mismatched", "unreadable"}
        assert ("missing_local_paper_evidence" in bundle.blockers) is not usable
        assert any(
            row["local_path"] == artifact.local_path
            for row in build_source_storage_audit(output_root)["rows"]
        ) is (present and identity != "unreadable")

    check(True, "matched")
    stored.write_bytes(b"not-gzip")
    check(True, "unreadable")
    stored.write_bytes(__import__("gzip").compress(b"different content"))
    check(True, "mismatched")
    stored.write_bytes(original)
    check(True, "matched")
    stored.unlink()
    check(False, "unverified")
    stored.write_bytes(original)
    check(True, "matched")


def test_external_payload_symlink_is_not_read(tmp_path: Path) -> None:
    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/10.1038-s41562-021-01083-y/article.html"
    )
    logical.parent.mkdir(parents=True)
    outside = tmp_path / "external.html"
    outside.write_bytes(b"private")
    logical.symlink_to(outside)
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith("papers/10.1038-s41562-021-01083-y/article.html")
    )
    assert artifact.fetch_status == "missing"
    assert artifact.byte_size is None


def test_gzip_without_receipt_reports_logical_and_stored_sizes(tmp_path: Path) -> None:
    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/10.1038-s41562-021-01083-y/article.html"
    )
    content = b"<html>" + b"x" * 500 + b"</html>"
    stored = write_source_artifact_bytes(logical, content)
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith("papers/10.1038-s41562-021-01083-y/article.html")
    )
    assert artifact.fetch_status == "archived"
    assert artifact.byte_size == len(content)
    assert artifact.storage_byte_size == stored.stat().st_size
    assert artifact.content_encoding == "gzip"


def test_public_refresh_invalidates_reference_stash_and_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna.sources.library import build_paper_registry

    output_root = tmp_path / "data"
    stash = tmp_path / "references"
    stash.mkdir()
    monkeypatch.setenv("BIJUX_POLLENOMICS_REFERENCE_STASH_ROOT", str(stash))
    invalidate_source_library_caches()

    def status() -> str:
        return next(
            p.local_reference_article_status
            for p in build_paper_registry(output_root)
            if p.paper_doi == "10.1038/s41562-021-01083-y"
        )

    assert status() == "missing"
    article = stash / "10.1038-s41562-021-01083-y.pdf"
    article.write_bytes(b"reference")
    assert status() == "missing"
    invalidate_source_library_caches()
    assert status() == "local_reference_staged"
    article.unlink()
    assert status() == "local_reference_staged"
    invalidate_source_library_caches()
    assert status() == "missing"


def test_boolean_receipt_size_is_not_an_integer_identity(tmp_path: Path) -> None:
    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/projects/PRJEB41594/archive_metadata.html"
    )
    write_source_artifact_bytes(logical, b"x", compress_html=False)
    receipt = logical.with_suffix(".html.metadata.json")
    receipt.write_text(json.dumps({"byte_size": True}))
    invalidate_source_library_caches()
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith("projects/PRJEB41594/archive_metadata.html")
    )
    assert artifact.fetch_status == "archived"
    assert artifact.byte_size == 1
    assert artifact.identity_status == "mismatched"


def test_source_replaced_during_measurement_is_not_a_mixed_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import gzip
    import os

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/10.1038-s41562-021-01083-y/article.html"
    )
    stored = write_source_artifact_bytes(logical, b"original")
    replacement = tmp_path / "replacement.gz"
    replacement.write_bytes(gzip.compress(b"replacement"))
    original_open = gzip.GzipFile

    def replace_before_read(*args: object, **kwargs: object) -> gzip.GzipFile:
        os.replace(replacement, stored)
        return original_open(*args, **kwargs)

    monkeypatch.setattr(gzip, "GzipFile", replace_before_read)
    invalidate_source_library_caches()
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith("papers/10.1038-s41562-021-01083-y/article.html")
    )
    assert artifact.fetch_status == "missing"
    assert artifact.byte_size is None


def test_receipt_symlink_is_refused_without_opening_its_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/projects/PRJEB41594/archive_metadata.html"
    )
    write_source_artifact_bytes(logical, b"content")
    outside = tmp_path / "outside.json"
    outside.write_text('{"byte_size": 7}')
    receipt = logical.with_suffix(".html.metadata.json")
    receipt.symlink_to(outside)
    original_read = Path.read_text

    def guarded_read(path: Path, *args: object, **kwargs: object) -> str:
        assert path != receipt and path != outside, "receipt target must not be read"
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", guarded_read)
    invalidate_source_library_caches()
    with pytest.raises(ValueError, match="symbolic link"):
        build_source_artifact_index(output_root)


@pytest.mark.parametrize("receipt_target", [False, True])
def test_replaced_source_entry_cannot_follow_external_symlink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, receipt_target: bool
) -> None:
    import os

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/projects/PRJEB41594/archive_metadata.html"
    )
    stored = write_source_artifact_bytes(logical, b"source", compress_html=False)
    receipt = logical.with_suffix(".html.metadata.json")
    receipt.write_text("{}")
    outside = tmp_path / "outside"
    outside.write_bytes(b"outside")
    target = receipt if receipt_target else stored
    original_open = os.open
    replaced = False

    def replacing_open(
        path: object, flags: int, *args: object, **kwargs: object
    ) -> int:
        nonlocal replaced
        if path == target.name and not replaced:
            replaced = True
            target.unlink()
            target.symlink_to(outside)
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", replacing_open)
    invalidate_source_library_caches()
    if receipt_target:
        with pytest.raises((ValueError, OSError)):
            build_source_artifact_index(output_root)
    else:
        artifact = next(
            a
            for a in build_source_artifact_index(output_root)
            if a.local_path.endswith("projects/PRJEB41594/archive_metadata.html")
        )
        assert artifact.fetch_status == "missing"
    assert replaced
    assert outside.read_bytes() == b"outside"


@pytest.mark.parametrize(
    "relative_path",
    [
        "projects/SRP073444/paper_table_s1_sample_bridge.csv",
        "projects/PRJEB59481/material_evidence_conflicts.csv",
    ],
)
def test_hardcoded_project_assets_use_confined_compressed_payloads(
    tmp_path: Path, relative_path: str
) -> None:
    import gzip

    output_root = tmp_path / "data"
    logical = output_root / "adna/governance/source_library" / relative_path
    logical.parent.mkdir(parents=True)
    stored = logical.with_name(logical.name + ".gz")
    stored.write_bytes(gzip.compress(b"header\nvalue\n"))
    invalidate_source_library_caches()
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith(relative_path)
    )
    assert artifact.fetch_status == "archived"
    assert artifact.byte_size == len(b"header\nvalue\n")
    assert artifact.storage_byte_size == stored.stat().st_size
    assert artifact.content_encoding == "gzip"
    assert artifact.storage_path and artifact.storage_path.endswith(".gz")
    stored.unlink()
    outside = tmp_path / "outside"
    outside.write_bytes(b"outside")
    logical.symlink_to(outside)
    invalidate_source_library_caches()
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith(relative_path)
    )
    assert artifact.fetch_status == "missing"


def test_parent_replaced_by_outside_symlink_before_open_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/projects/PRJEB41594/archive_metadata.html"
    )
    write_source_artifact_bytes(logical, b"source", compress_html=False)
    receipt = logical.with_suffix(".html.metadata.json")
    receipt.write_text("{}")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / receipt.name).write_text("{}")
    project = logical.parent
    original_open = os.open
    replaced = False
    opened_target = False

    def replacing_open(
        path: object, flags: int, *args: object, **kwargs: object
    ) -> int:
        nonlocal replaced, opened_target
        if path == project.name and not replaced:
            replaced = True
            project.rename(tmp_path / "saved-project")
            project.symlink_to(outside, target_is_directory=True)
        if replaced and path == receipt.name:
            opened_target = True
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", replacing_open)
    invalidate_source_library_caches()
    with pytest.raises(ValueError, match="directory"):
        build_source_artifact_index(output_root)
    assert replaced
    assert not opened_target


@pytest.mark.parametrize("identity", ["matched", "mismatched", "unverified"])
def test_supplement_and_paper_manifests_respect_zip_receipt_identity(
    tmp_path: Path, identity: str
) -> None:
    import zipfile

    from bijux_pollenomics.adna.sources.library import (
        build_supplement_registry,
        build_supplement_zip_member_registry,
    )
    from bijux_pollenomics.adna.sources.library.registries.supplements import (
        _paper_manifest_rows,
    )

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/synthetic/supplementary/table.zip"
    )
    logical.parent.mkdir(parents=True)
    with zipfile.ZipFile(logical, "w") as archive:
        archive.writestr("specimens.csv", "id\n1\n")
    receipt = logical.with_suffix(".zip.metadata.json")
    receipt.write_text(
        json.dumps(
            {"paper_doi": "10.1234/synthetic", "artifact_kind": "supplementary_zip"}
        )
    )
    if identity != "unverified":
        refresh_source_artifact_receipt(logical, output_root=output_root)
    if identity == "mismatched":
        metadata = json.loads(receipt.read_text())
        metadata["content_sha256"] = "0" * 64
        receipt.write_text(json.dumps(metadata))
    invalidate_source_library_caches()
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith("synthetic/supplementary/table.zip")
    )
    assert artifact.identity_status == identity
    supplement = next(
        row
        for row in build_supplement_registry(output_root)
        if row.artifact_id == artifact.artifact_id
    )
    assert supplement.identity_status == identity
    manifest = _paper_manifest_rows(output_root, "10.1234/synthetic")
    parent = next(
        row
        for row in manifest
        if row["artifact_id"] == artifact.artifact_id
        and row["row_kind"] == "archived_asset"
    )
    assert parent["identity_status"] == identity
    members = [
        row
        for row in build_supplement_zip_member_registry(output_root)
        if row["parent_artifact_id"] == artifact.artifact_id
    ]
    assert bool(members) is (identity != "mismatched")
    assert all(row["identity_status"] == identity for row in members)
    manifest_members = [row for row in manifest if row["row_kind"] == "zip_member"]
    assert bool(manifest_members) is (identity != "mismatched")
    assert all(row["identity_status"] == identity for row in manifest_members)


def test_paper_manifest_preserves_mismatched_article_identity(tmp_path: Path) -> None:
    from bijux_pollenomics.adna.sources.library.registries.supplements import (
        _paper_manifest_rows,
    )

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/10.1038-s41562-021-01083-y/article.html"
    )
    write_source_artifact_bytes(logical, b"<html>paper</html>")
    receipt = logical.with_suffix(".html.metadata.json")
    receipt.write_text("{}")
    refresh_source_artifact_receipt(logical, output_root=output_root)
    payload = json.loads(receipt.read_text())
    payload["content_sha256"] = "0" * 64
    receipt.write_text(json.dumps(payload))
    invalidate_source_library_caches()
    row = next(
        row
        for row in _paper_manifest_rows(output_root, "10.1038/s41562-021-01083-y")
        if row["local_path"].endswith("article.html")
    )
    assert row["fetch_status"] == "archived"
    assert row["identity_status"] == "mismatched"


def test_zip_member_reader_rechecks_cached_payload_identity(tmp_path: Path) -> None:
    import zipfile

    from bijux_pollenomics.adna.sources.library import (
        build_supplement_zip_member_registry,
    )

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/synthetic/supplementary/table.zip"
    )
    logical.parent.mkdir(parents=True)
    with zipfile.ZipFile(logical, "w") as archive:
        archive.writestr("original.csv", "one")
    receipt = logical.with_suffix(".zip.metadata.json")
    receipt.write_text(
        json.dumps(
            {"paper_doi": "10.1234/synthetic", "artifact_kind": "supplementary_zip"}
        )
    )
    refresh_source_artifact_receipt(logical, output_root=output_root)
    invalidate_source_library_caches()
    assert (
        next(
            a
            for a in build_source_artifact_index(output_root)
            if a.local_path.endswith("table.zip")
        ).identity_status
        == "matched"
    )
    with zipfile.ZipFile(logical, "w") as archive:
        archive.writestr("replacement.csv", "two")
    assert not build_supplement_zip_member_registry(output_root)


def test_compressed_zip_members_use_measured_stored_file(tmp_path: Path) -> None:
    import gzip
    import io
    import zipfile

    from bijux_pollenomics.adna.sources.library import (
        build_supplement_zip_member_registry,
    )

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/synthetic/supplementary/table.zip"
    )
    logical.parent.mkdir(parents=True)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("specimens.csv", "id\n1\n")
    logical.with_name(logical.name + ".gz").write_bytes(
        gzip.compress(buffer.getvalue())
    )
    receipt = logical.with_suffix(".zip.metadata.json")
    receipt.write_text(
        json.dumps(
            {"paper_doi": "10.1234/synthetic", "artifact_kind": "supplementary_zip"}
        )
    )
    refresh_source_artifact_receipt(logical, output_root=output_root)
    invalidate_source_library_caches()
    rows = build_supplement_zip_member_registry(output_root)
    assert len(rows) == 1
    assert rows[0]["member_name"] == "specimens.csv"
    assert rows[0]["identity_status"] == "matched"


def test_invalid_zip_inspection_is_not_published_as_an_archived_member(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.adna.sources.library.registries.supplements import (
        _paper_manifest_rows,
    )

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/synthetic/supplementary/table.zip"
    )
    logical.parent.mkdir(parents=True)
    logical.write_bytes(b"not a zip")
    receipt = logical.with_suffix(".zip.metadata.json")
    receipt.write_text(
        json.dumps(
            {"paper_doi": "10.1234/synthetic", "artifact_kind": "supplementary_zip"}
        )
    )
    refresh_source_artifact_receipt(logical, output_root=output_root)
    invalidate_source_library_caches()
    rows = _paper_manifest_rows(output_root, "10.1234/synthetic")
    assert not [row for row in rows if row["row_kind"] == "zip_member"]
    inspection = next(row for row in rows if row["row_kind"] == "zip_inspection")
    assert inspection["fetch_status"] == "unreadable"
    assert inspection["inferred_purpose"] == "invalid_zip_bundle"


def test_curated_zip_without_receipt_remains_available_as_unverified(
    tmp_path: Path,
) -> None:
    import zipfile

    from bijux_pollenomics.adna.sources.library import (
        build_supplement_zip_member_registry,
    )

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/10.1038-s42003-021-02794-8/supplementary/42003_2021_2794_MOESM4_ESM.zip"
    )
    logical.parent.mkdir(parents=True)
    with zipfile.ZipFile(logical, "w") as archive:
        archive.writestr("legacy.csv", "id\n1\n")
    invalidate_source_library_caches()
    artifact = next(
        a
        for a in build_source_artifact_index(output_root)
        if a.local_path.endswith(logical.name)
    )
    assert artifact.fetch_status == "archived"
    assert artifact.identity_status == "unverified"
    member = next(
        row
        for row in build_supplement_zip_member_registry(output_root)
        if row["parent_artifact_id"] == artifact.artifact_id
    )
    assert member["member_name"] == "legacy.csv"
    assert member["identity_status"] == "unverified"
