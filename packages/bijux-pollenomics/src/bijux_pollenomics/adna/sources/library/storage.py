"""aDNA source artifact storage, indexing, and reference-stash discovery."""

from __future__ import annotations

import gzip
import json
import os
import stat
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from hashlib import sha256
from pathlib import Path
from typing import Any, BinaryIO, TypedDict

from bijux_pollenomics.adna.sources.archive import build_archive_project_catalog
from bijux_pollenomics.adna.workflow.paths import (
    adna_source_library_root,
)
from bijux_pollenomics.adna.workflow.source_artifacts import (
    resolve_source_artifact_path,
)
from bijux_pollenomics.core.filesystem.anchors import DirectoryAnchor

from .artifact_types import (
    _content_type_from_filename,
)
from .models import (
    SOURCE_LIBRARY_SCHEMA_VERSION,
    AdnaSourceArtifact,
    _PaperSourceSpec,
)
from .specifications import (
    _doi_slug,
    _expand_remote_assets,
    _paper_source_specs,
    _project_remote_assets,
)


def _source_stamp(node: os.stat_result) -> tuple[int, ...]:
    return (
        node.st_dev,
        node.st_ino,
        node.st_mode,
        node.st_size,
        node.st_mtime_ns,
        node.st_ctime_ns,
    )


@contextmanager
def _open_source_file(path: Path, root: Path) -> Iterator[BinaryIO]:
    """Open a regular source through held, checked directory capabilities."""
    path = path.absolute()
    root = root.absolute()
    if not path.is_relative_to(root) or path == root:
        raise ValueError("Source path escapes its governing root")
    if not all(hasattr(os, flag) for flag in ("O_NOFOLLOW", "O_NONBLOCK")):
        raise ValueError("Descriptor-bound source reads are unsupported")
    with DirectoryAnchor(path.parent) as anchor:
        before = os.stat(path.name, dir_fd=anchor.fd, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Source must be an ordinary file, not a symbolic link")
        descriptor = os.open(
            path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=anchor.fd
        )
        try:
            if _source_stamp(os.fstat(descriptor)) != _source_stamp(before):
                raise ValueError("Source changed while opening")
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                yield stream
            if _source_stamp(os.fstat(descriptor)) != _source_stamp(
                before
            ) or _source_stamp(
                os.stat(path.name, dir_fd=anchor.fd, follow_symlinks=False)
            ) != _source_stamp(before):
                raise ValueError("Source changed while reading")
            anchor.check()
        finally:
            os.close(descriptor)


def _read_source_receipt(path: Path, root: Path) -> dict[str, Any]:
    """Read a receipt through its governing source-library capability."""
    if not path.parent.exists():
        return {}
    try:
        with _open_source_file(path, root) as stream:
            payload = json.load(stream)
    except FileNotFoundError:
        return {}
    if not isinstance(payload, dict):
        raise TypeError("Source receipt must be a JSON object")
    return payload


class _PayloadMeasurement(TypedDict):
    stored_path: Path
    byte_size: int | None
    storage_byte_size: int
    content_sha256: str | None
    storage_sha256: str
    identity_status: str


def _measure_open_payload(
    stream: BinaryIO, stored: Path, receipt: dict[str, object]
) -> _PayloadMeasurement:
    """Measure one held file and compare it with the declared receipt."""
    logical_size: int | None = None
    logical_digest: str | None = None
    storage_hash = sha256()
    storage_size = 0
    stream.seek(0)
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        storage_hash.update(chunk)
        storage_size += len(chunk)
    stream.seek(0)
    logical_hash = sha256()
    count = 0
    try:
        if stored.suffix == ".gz":
            with gzip.GzipFile(fileobj=stream, mode="rb") as logical:
                for chunk in iter(lambda: logical.read(1024 * 1024), b""):
                    logical_hash.update(chunk)
                    count += len(chunk)
        else:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                logical_hash.update(chunk)
                count += len(chunk)
        logical_size = count
        logical_digest = logical_hash.hexdigest()
        status = "unverified"
    except (OSError, EOFError, zlib.error):
        status = "unreadable"
    observed: _PayloadMeasurement = {
        "stored_path": stored,
        "byte_size": logical_size,
        "storage_byte_size": storage_size,
        "content_sha256": logical_digest,
        "storage_sha256": storage_hash.hexdigest(),
        "identity_status": status,
    }
    if status != "unreadable":
        invalid_size = any(
            value is not None and (type(value) is not int or value < 0)
            for value in (receipt.get("byte_size"), receipt.get("storage_byte_size"))
        )
        mismatch = (
            invalid_size
            or (
                receipt.get("byte_size") is not None
                and receipt["byte_size"] != logical_size
            )
            or (
                receipt.get("storage_byte_size") is not None
                and receipt["storage_byte_size"] != storage_size
            )
            or (
                receipt.get("content_sha256") is not None
                and receipt["content_sha256"] != logical_digest
            )
            or (
                receipt.get("storage_sha256") is not None
                and receipt["storage_sha256"] != observed["storage_sha256"]
            )
        )
        if mismatch:
            observed["identity_status"] = "mismatched"
        elif (
            receipt.get("content_sha256") is not None
            or receipt.get("storage_sha256") is not None
        ):
            observed["identity_status"] = "matched"
    return observed


def _source_payload_available(
    path: Path, receipt: dict[str, object], root: Path
) -> _PayloadMeasurement | None:
    """Measure a confined payload and report its receipt consistency."""
    stored = resolve_source_artifact_path(path)
    try:
        with _open_source_file(stored, root) as stream:
            return _measure_open_payload(stream, stored, receipt)
    except (OSError, ValueError):
        return None


def _payload_fetch_status(measured: _PayloadMeasurement | None) -> str:
    if measured is None:
        return "missing"
    return "unreadable" if measured["identity_status"] == "unreadable" else "archived"


def _source_library_cache_key(output_root: Path) -> str:
    return str(Path(output_root).resolve())


def build_source_artifact_index(output_root: Path) -> tuple[AdnaSourceArtifact, ...]:
    """Return a cached source snapshot; invalidate it after external changes."""
    return _build_source_artifact_index_cached(_source_library_cache_key(output_root))


def build_source_storage_audit(output_root: Path) -> dict[str, object]:
    """Return storage posture for tracked local source artifacts."""
    artifacts = build_source_artifact_index(output_root)
    archived_artifacts = tuple(
        artifact for artifact in artifacts if artifact.fetch_status == "archived"
    )
    html_artifacts = tuple(
        artifact
        for artifact in archived_artifacts
        if artifact.local_path.endswith(".html")
    )
    compressed_html_artifacts = tuple(
        artifact
        for artifact in html_artifacts
        if artifact.content_encoding == "gzip"
        or str(artifact.storage_path or "").endswith(".html.gz")
    )
    rows = []
    for artifact in html_artifacts:
        rows.append(
            {
                "artifact_id": artifact.artifact_id,
                "artifact_kind": artifact.artifact_kind,
                "paper_doi": artifact.paper_doi,
                "local_path": artifact.local_path,
                "storage_path": artifact.storage_path or artifact.local_path,
                "content_encoding": artifact.content_encoding or "identity",
                "identity_status": artifact.identity_status,
                "byte_size": artifact.byte_size,
                "storage_byte_size": artifact.storage_byte_size,
                "project_accessions": list(artifact.project_accessions),
            }
        )
    rows.sort(key=lambda item: (str(item["paper_doi"] or ""), str(item["artifact_id"])))
    return {
        "schema_version": SOURCE_LIBRARY_SCHEMA_VERSION,
        "archived_artifact_count": len(archived_artifacts),
        "archived_html_artifact_count": len(html_artifacts),
        "compressed_html_artifact_count": len(compressed_html_artifacts),
        "uncompressed_html_artifact_count": len(html_artifacts)
        - len(compressed_html_artifacts),
        "archived_payload_byte_count": sum(
            artifact.byte_size or 0 for artifact in archived_artifacts
        ),
        "archived_storage_byte_count": sum(
            (
                artifact.storage_byte_size
                if artifact.storage_byte_size is not None
                else (artifact.byte_size or 0)
            )
            for artifact in archived_artifacts
        ),
        "html_payload_byte_count": sum(
            artifact.byte_size or 0 for artifact in html_artifacts
        ),
        "html_storage_byte_count": sum(
            (
                artifact.storage_byte_size
                if artifact.storage_byte_size is not None
                else (artifact.byte_size or 0)
            )
            for artifact in html_artifacts
        ),
        "rows": rows,
    }


def _build_source_artifact_index_uncached(
    output_root: Path,
) -> tuple[AdnaSourceArtifact, ...]:
    output_root = Path(output_root)
    rows = list(_iter_materialized_artifacts(output_root))
    return tuple(
        sorted(rows, key=lambda item: (item.paper_doi or "", item.artifact_id))
    )


@cache
def _build_source_artifact_index_cached(
    output_root_key: str,
) -> tuple[AdnaSourceArtifact, ...]:
    return _build_source_artifact_index_uncached(Path(output_root_key))


def _retained_galician_paper_artifacts(
    output_root: Path, spec: _PaperSourceSpec, projects: tuple[str, ...]
) -> tuple[AdnaSourceArtifact, ...]:
    """Bind existing captures without inventing a new download or moving originals."""
    repository = output_root.parent
    review_path = (
        repository / "docs/report/source-relations/dna-scope/galician-cattle-paper.json"
    )
    identities: dict[str, dict[str, object]] = {}
    if review_path.is_file():
        with _open_source_file(review_path, repository) as stream:
            raw = stream.read()
        if (
            sha256(raw).hexdigest()
            != "34f3899c37c437d55c8a891d834a7f119edf4ede46f076da03160e9f31a8b567"
        ):
            raise ValueError("Galician retained source review changed")
        review = json.loads(raw)
        for key, identity in review["sources"].items():
            review_relative = Path(identity["path"])
            if review_relative.is_absolute() or ".." in review_relative.parts:
                raise ValueError("Galician retained source escapes repository")
            source = repository / review_relative
            if not source.is_file():
                continue
            with _open_source_file(source, repository) as stream:
                payload = stream.read()
            if (
                len(payload) != identity["bytes"]
                or sha256(payload).hexdigest() != identity["sha256"]
            ):
                raise ValueError(f"Galician retained source differs: {key}")
            identities[key] = identity
    rows = []
    for key, filename, kind, url in (
        ("article", "article.html", "article_html", spec.article_source_url),
        (
            "correction",
            "correction.html",
            "paper_correction_html",
            "https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0269578",
        ),
        (
            "dating_table",
            "dating-table.xlsx",
            "supplementary_xlsx",
            "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0249537.s001&type=supplementary",
        ),
        (
            "mapping_table",
            "mapping-table.xlsx",
            "supplementary_xlsx",
            "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0249537.s002&type=supplementary",
        ),
    ):
        relative = "adna/review/galician_cattle/" + filename
        source = output_root / relative
        identity = identities.get(key)
        exists = identity is not None
        if identity is not None and identity["path"] != "data/" + relative:
            raise ValueError("Galician retained source binding differs")
        size_value = identity["bytes"] if identity is not None else None
        if size_value is not None and type(size_value) is not int:
            raise ValueError("Galician retained source size must be an integer")
        size: int | None = size_value
        rows.append(
            AdnaSourceArtifact(
                artifact_id=_artifact_id(spec.doi, filename),
                artifact_kind=kind,
                label=key.replace("_", " "),
                source_url=url,
                local_path=relative,
                fetch_status="archived" if exists else "missing",
                remote_note="Original retained capture authenticated against the reviewed sixteen-source paper/ENA binding; no new acquisition or specimen admission.",
                project_accessions=projects,
                paper_doi=spec.doi,
                content_type=_content_type_from_filename(filename) if exists else None,
                byte_size=size,
                storage_path=relative if exists else None,
                storage_byte_size=size,
            )
        )
    return tuple(rows)


def _iter_materialized_artifacts(output_root: Path) -> tuple[AdnaSourceArtifact, ...]:
    source_root = adna_source_library_root(Path(output_root))
    rows: list[AdnaSourceArtifact] = []
    seen_artifact_ids: set[str] = set()
    catalog = build_archive_project_catalog()
    for project in catalog:
        local_path = (
            source_root
            / "projects"
            / project.project_accession
            / "archive_metadata.html"
        )
        metadata_path = local_path.with_suffix(local_path.suffix + ".metadata.json")
        fetch_status = "missing"
        content_type = None
        byte_size = None
        storage_path = None
        storage_byte_size = None
        content_encoding = None
        payload = _read_source_receipt(metadata_path, source_root)
        measured = _source_payload_available(local_path, payload, source_root)
        if metadata_path.is_file() and measured is not None:
            fetch_status = _payload_fetch_status(measured)
            content_type = payload.get("content_type")
            byte_size = measured["byte_size"]
            stored_path = measured["stored_path"]
            storage_path = str(stored_path.relative_to(output_root))
            storage_byte_size = measured["storage_byte_size"]
            content_encoding = "gzip" if stored_path.suffix == ".gz" else None
        elif measured is not None:
            fetch_status = _payload_fetch_status(measured)
            stored_path = measured["stored_path"]
            byte_size = measured["byte_size"]
            storage_path = str(stored_path.relative_to(output_root))
            storage_byte_size = measured["storage_byte_size"]
            content_encoding = "gzip" if stored_path.suffix == ".gz" else None
        rows.append(
            AdnaSourceArtifact(
                artifact_id=f"{project.project_accession}:archive_metadata.html",
                artifact_kind="archive_metadata_html",
                label="archive metadata page",
                source_url=project.metadata_url,
                local_path=str(local_path.relative_to(output_root)),
                fetch_status=fetch_status,
                remote_note="Archive-facing metadata page captured for the tracked accession.",
                project_accessions=(project.project_accession,),
                paper_doi=None
                if project.paper_linkage is None
                else project.paper_linkage.doi,
                content_type=content_type,
                byte_size=byte_size,
                storage_path=storage_path,
                storage_byte_size=storage_byte_size,
                content_encoding=content_encoding,
                identity_status=measured["identity_status"]
                if measured is not None
                else "unverified",
            )
        )
        seen_artifact_ids.add(f"{project.project_accession}:archive_metadata.html")
        for remote in _project_remote_assets(project.project_accession):
            asset_path = source_root / remote.relative_path
            metadata_path = asset_path.with_suffix(asset_path.suffix + ".metadata.json")
            metadata = _read_source_receipt(metadata_path, source_root)
            measured = _source_payload_available(asset_path, metadata, source_root)
            artifact_id = f"{project.project_accession}:{asset_path.name}"
            rows.append(
                AdnaSourceArtifact(
                    artifact_id=artifact_id,
                    artifact_kind=remote.artifact_kind,
                    label=remote.label,
                    source_url=remote.source_url,
                    local_path=str(asset_path.relative_to(output_root)),
                    fetch_status=_payload_fetch_status(measured),
                    remote_note=remote.remote_note,
                    project_accessions=(project.project_accession,),
                    paper_doi=(
                        None
                        if project.paper_linkage is None
                        else project.paper_linkage.doi
                    ),
                    content_type=metadata.get("content_type"),
                    byte_size=measured["byte_size"] if measured is not None else None,
                    storage_path=(
                        str(measured["stored_path"].relative_to(output_root))
                        if measured is not None
                        else None
                    ),
                    storage_byte_size=measured["storage_byte_size"]
                    if measured is not None
                    else None,
                    content_encoding=(
                        "gzip" if measured["stored_path"].suffix == ".gz" else None
                    )
                    if measured is not None
                    else None,
                    identity_status=measured["identity_status"]
                    if measured is not None
                    else "unverified",
                )
            )
            seen_artifact_ids.add(artifact_id)
            receipt_measurement = (
                _source_payload_available(metadata_path, {}, source_root)
                if metadata_path.is_file()
                else None
            )
            if receipt_measurement is not None:
                receipt_id = f"{project.project_accession}:{metadata_path.name}"
                rows.append(
                    AdnaSourceArtifact(
                        artifact_id=receipt_id,
                        artifact_kind="source_receipt_json",
                        label=f"capture receipt for {remote.label}",
                        source_url=remote.source_url,
                        local_path=str(metadata_path.relative_to(output_root)),
                        fetch_status="archived",
                        remote_note=(
                            "Capture receipt preserves source URL, byte and digest "
                            "identity, licensing, and evidence locators."
                        ),
                        project_accessions=(project.project_accession,),
                        paper_doi=(
                            None
                            if project.paper_linkage is None
                            else project.paper_linkage.doi
                        ),
                        content_type="application/json",
                        byte_size=receipt_measurement["byte_size"],
                        storage_path=str(metadata_path.relative_to(output_root)),
                        storage_byte_size=receipt_measurement["byte_size"],
                    )
                )
                seen_artifact_ids.add(receipt_id)
        if project.project_accession == "SRP073444":
            for filename, artifact_kind, label, content_type in (
                (
                    "paper_table_s1_sample_bridge.csv",
                    "paper_supplementary_sample_bridge_csv",
                    "paper Table S1 to BioSample bridge",
                    "text/csv",
                ),
                (
                    "paper_table_s1_sample_bridge.csv.metadata.json",
                    "source_receipt_json",
                    "paper Table S1 bridge provenance",
                    "application/json",
                ),
            ):
                asset_path = (
                    source_root / "projects" / project.project_accession / filename
                )
                measured_asset = _source_payload_available(asset_path, {}, source_root)
                exists = measured_asset is not None
                rows.append(
                    AdnaSourceArtifact(
                        artifact_id=f"{project.project_accession}:{filename}",
                        artifact_kind=artifact_kind,
                        label=label,
                        source_url=(
                            "https://www.ebi.ac.uk/europepmc/webservices/rest/"
                            "PMC5324683/supplementaryFiles"
                        ),
                        local_path=str(asset_path.relative_to(output_root)),
                        fetch_status=_payload_fetch_status(measured_asset),
                        remote_note=(
                            "Curated exact specimen bridge from the primary paper "
                            "supplement; archive accessions remain distinct."
                        ),
                        project_accessions=(project.project_accession,),
                        paper_doi=(
                            None
                            if project.paper_linkage is None
                            else project.paper_linkage.doi
                        ),
                        content_type=content_type if exists else None,
                        byte_size=measured_asset["byte_size"]
                        if measured_asset is not None
                        else None,
                        storage_path=(
                            str(measured_asset["stored_path"].relative_to(output_root))
                            if measured_asset is not None
                            else None
                        ),
                        storage_byte_size=measured_asset["storage_byte_size"]
                        if measured_asset is not None
                        else None,
                        content_encoding="gzip"
                        if exists
                        and measured_asset is not None
                        and measured_asset["stored_path"].suffix == ".gz"
                        else None,
                    )
                )
                seen_artifact_ids.add(f"{project.project_accession}:{filename}")
        if project.project_accession == "PRJEB59481":
            for filename, artifact_kind in (
                (
                    "material_evidence_conflicts.json",
                    "material_evidence_conflict_json",
                ),
                (
                    "material_evidence_conflicts.csv",
                    "material_evidence_conflict_csv",
                ),
            ):
                artifact_path = (
                    source_root / "projects" / project.project_accession / filename
                )
                artifact_id = f"{project.project_accession}:{filename}"
                measured_asset = _source_payload_available(
                    artifact_path, {}, source_root
                )
                exists = measured_asset is not None
                rows.append(
                    AdnaSourceArtifact(
                        artifact_id=artifact_id,
                        artifact_kind=artifact_kind,
                        label="unresolved ENA-versus-supplement material evidence",
                        source_url="",
                        local_path=str(artifact_path.relative_to(output_root)),
                        fetch_status=_payload_fetch_status(measured_asset),
                        remote_note=(
                            "Source-derived conflict ledger preserves both anatomical "
                            "claims without selecting either one."
                        ),
                        project_accessions=(project.project_accession,),
                        paper_doi=(
                            None
                            if project.paper_linkage is None
                            else project.paper_linkage.doi
                        ),
                        content_type=_content_type_from_filename(filename),
                        byte_size=measured_asset["byte_size"]
                        if measured_asset is not None
                        else None,
                        storage_path=(
                            str(measured_asset["stored_path"].relative_to(output_root))
                            if measured_asset is not None
                            else None
                        ),
                        storage_byte_size=(
                            measured_asset["storage_byte_size"]
                            if measured_asset is not None
                            else None
                        ),
                        content_encoding="gzip"
                        if exists
                        and measured_asset is not None
                        and measured_asset["stored_path"].suffix == ".gz"
                        else None,
                    )
                )
                seen_artifact_ids.add(artifact_id)
    for doi, spec in _paper_source_specs().items():
        projects = tuple(
            sorted(
                project.project_accession
                for project in catalog
                if project.paper_linkage is not None
                and project.paper_linkage.doi == doi
            )
        )
        if doi == "10.1371/journal.pone.0249537":
            rows.extend(_retained_galician_paper_artifacts(output_root, spec, projects))
            continue
        for remote in _expand_remote_assets(spec, catalog):
            local_path = source_root / remote.relative_path
            metadata_path = local_path.with_suffix(local_path.suffix + ".metadata.json")
            fetch_status = "missing"
            content_type = None
            byte_size = None
            storage_path = None
            storage_byte_size = None
            content_encoding = None
            payload = _read_source_receipt(metadata_path, source_root)
            measured = _source_payload_available(local_path, payload, source_root)
            if metadata_path.is_file() and measured is not None:
                fetch_status = _payload_fetch_status(measured)
                content_type = payload.get("content_type")
                byte_size = measured["byte_size"]
                stored_path = measured["stored_path"]
                storage_path = str(stored_path.relative_to(output_root))
                storage_byte_size = measured["storage_byte_size"]
                content_encoding = "gzip" if stored_path.suffix == ".gz" else None
            elif measured is not None:
                fetch_status = _payload_fetch_status(measured)
                stored_path = measured["stored_path"]
                byte_size = measured["byte_size"]
                storage_path = str(stored_path.relative_to(output_root))
                storage_byte_size = measured["storage_byte_size"]
                content_encoding = "gzip" if stored_path.suffix == ".gz" else None
            rows.append(
                AdnaSourceArtifact(
                    artifact_id=_artifact_id(doi, local_path.name),
                    artifact_kind=remote.artifact_kind,
                    label=remote.label,
                    source_url=remote.source_url,
                    local_path=str(local_path.relative_to(output_root)),
                    fetch_status=fetch_status,
                    remote_note=remote.remote_note,
                    project_accessions=projects,
                    paper_doi=doi,
                    content_type=content_type,
                    byte_size=byte_size,
                    storage_path=storage_path,
                    storage_byte_size=storage_byte_size,
                    content_encoding=content_encoding,
                    identity_status=measured["identity_status"]
                    if measured is not None
                    else "unverified",
                )
            )
            seen_artifact_ids.add(_artifact_id(doi, local_path.name))
            receipt_measurement = (
                _source_payload_available(metadata_path, {}, source_root)
                if remote.artifact_kind == "article_full_text_xml"
                and metadata_path.is_file()
                else None
            )
            if receipt_measurement is not None:
                receipt_id = _artifact_id(doi, metadata_path.name)
                rows.append(
                    AdnaSourceArtifact(
                        artifact_id=receipt_id,
                        artifact_kind="source_receipt_json",
                        label=f"capture receipt for {remote.label}",
                        source_url=remote.source_url,
                        local_path=str(metadata_path.relative_to(output_root)),
                        fetch_status="archived",
                        remote_note=(
                            "Capture receipt preserves source URL, byte and digest "
                            "identity, licensing, and evidence locators."
                        ),
                        project_accessions=projects,
                        paper_doi=doi,
                        content_type="application/json",
                        byte_size=receipt_measurement["byte_size"],
                        storage_path=str(metadata_path.relative_to(output_root)),
                        storage_byte_size=receipt_measurement["byte_size"],
                    )
                )
                seen_artifact_ids.add(receipt_id)
    for metadata_path in sorted(
        source_root.glob("papers/*/supplementary/*.*.metadata.json")
    ):
        payload = _read_source_receipt(metadata_path, source_root)
        paper_doi = str(payload.get("paper_doi", "")).strip()
        artifact_path = Path(str(metadata_path)[: -len(".metadata.json")])
        artifact_id = _artifact_id(paper_doi, artifact_path.name)
        if not paper_doi or artifact_id in seen_artifact_ids:
            continue
        measured = _source_payload_available(artifact_path, payload, source_root)
        rows.append(
            AdnaSourceArtifact(
                artifact_id=artifact_id,
                artifact_kind=str(payload.get("artifact_kind", "supplementary_other")),
                label=str(payload.get("artifact_label", artifact_path.name)),
                source_url=str(payload.get("source_url", "")),
                local_path=str(artifact_path.relative_to(output_root)),
                fetch_status=_payload_fetch_status(measured),
                remote_note=str(payload.get("source_note", "")),
                project_accessions=tuple(
                    str(item) for item in payload.get("project_accessions", [])
                ),
                paper_doi=paper_doi,
                content_type=payload.get("content_type"),
                byte_size=measured["byte_size"] if measured is not None else None,
                storage_path=str(measured["stored_path"].relative_to(output_root))
                if measured is not None
                else None,
                storage_byte_size=measured["storage_byte_size"]
                if measured is not None
                else None,
                content_encoding=(
                    "gzip" if measured["stored_path"].suffix == ".gz" else None
                )
                if measured is not None
                else None,
                identity_status=measured["identity_status"]
                if measured is not None
                else "unverified",
            )
        )
        seen_artifact_ids.add(artifact_id)
    return tuple(rows)


def _artifact_id(doi: str, filename: str) -> str:
    return f"{_doi_slug(doi)}:{filename}"
