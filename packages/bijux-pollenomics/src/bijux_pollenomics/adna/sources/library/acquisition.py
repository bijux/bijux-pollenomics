"""Fail-closed remote aDNA source capture."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime
import hashlib
from http.client import IncompleteRead
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse

from defusedxml import ElementTree as ET  # type: ignore[import-untyped]

from bijux_pollenomics.adna.sources.archive import build_archive_project_catalog
from bijux_pollenomics.adna.workflow.paths import (
    adna_source_library_root,
)
from bijux_pollenomics.adna.workflow.source_artifacts import (
    SourceArtifactContentDriftError,
    read_source_artifact_bytes,
    resolve_source_artifact_path,
    source_artifact_exists,
    write_source_artifact_bytes,
)
from bijux_pollenomics.core.files import write_json
from bijux_pollenomics.core.http import BINARY_MAX_BYTES
from bijux_pollenomics.core.xml_security import (
    UnsafeXmlSourceError,
    parse_hardened_xml,
)

from .cache_control import _clear_source_library_caches
from .models import (
    _CAPTURE_REFUSAL_SCHEMA_VERSION,
    _USER_AGENT,
    SOURCE_LIBRARY_SCHEMA_VERSION,
    _PendingSourceCapture,
    _SourceCaptureAssessment,
    _SourceCaptureDisposition,
)
from .receipts.acquisition import (
    AcquisitionReceipts,
    SourceAcquisitionReport,
    TransportPolicy,
)
from .receipts.metadata import _official_source_receipt_metadata
from .specifications import (
    _expand_remote_assets,
    _paper_source_specs,
    _project_remote_assets,
)
from .transport import SourceTransportPolicyError, download_source


def refresh_source_library(
    output_root: Path,
    *,
    downloader: Callable[[str], tuple[bytes, str]] | None = None,
) -> SourceAcquisitionReport:
    """Refresh source captures and record each attempted request.

    A supplied downloader owns its transfer policy. The acquisition pipeline
    limits the returned body before publication and records the outcome.
    """
    _clear_source_library_caches()
    output_root = Path(output_root).absolute()
    transport = _download_url if downloader is None else downloader
    transport_policy: TransportPolicy = (
        "built_in" if downloader is None else "caller_managed"
    )
    source_root = adna_source_library_root(output_root)
    source_root.mkdir(parents=True, exist_ok=True)
    refusal_paths: list[Path] = []
    pending_captures: list[_PendingSourceCapture] = []
    retrieved_at_utc = (
        datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )
    receipts = AcquisitionReceipts(output_root, retrieved_at_utc)

    def acquire(
        logical_path: Path,
        source_url: str,
        *,
        artifact_kind: str,
        metadata: dict[str, object],
    ) -> bool:
        path, row = receipts.start(
            logical_path,
            source_url,
            metadata=metadata,
            transport_policy=transport_policy,
        )
        try:
            payload, content_type = transport(source_url)
            if len(payload) > BINARY_MAX_BYTES:
                raise SourceTransportPolicyError("response_size_limit")
        except (IncompleteRead, SourceTransportPolicyError) as error:
            receipts.record(
                path,
                row,
                "refused",
                diagnostic=(
                    error.reason
                    if isinstance(error, SourceTransportPolicyError)
                    else "response_body_refused"
                ),
                existing_capture_present=source_artifact_exists(logical_path),
            )
            refusal_paths.append(path)
            return False
        except (OSError, ValueError) as error:
            if isinstance(error, HTTPError):
                diagnostic = "http_error"
                http_status = error.code if type(error.code) is int else None
            else:
                diagnostic = (
                    "timeout"
                    if isinstance(error, TimeoutError)
                    else "transport_error"
                    if isinstance(error, OSError)
                    else "invalid_request"
                )
                http_status = None
            receipts.record(
                path,
                row,
                "unavailable",
                diagnostic=diagnostic,
                http_status=http_status,
                existing_capture_present=source_artifact_exists(logical_path),
            )
            return True

        assessment = _assess_downloaded_source_capture(
            output_root=output_root,
            logical_path=logical_path,
            source_url=source_url,
            payload=payload,
            content_type=content_type,
        )
        refused = assessment.disposition is _SourceCaptureDisposition.REFUSED
        receipts.record(
            path,
            row,
            "refused" if refused else "succeeded",
            diagnostic=assessment.disposition.value,
            byte_size=len(payload),
            response_sha256=hashlib.sha256(payload).hexdigest(),
            refusal_path=(
                assessment.refusal_path.relative_to(output_root).as_posix()
                if assessment.refusal_path is not None
                else None
            ),
        )
        if refused:
            if assessment.refusal_path is None:
                raise RuntimeError("aDNA source refusal lacks an evidence path")
            refusal_paths.append(assessment.refusal_path)
            return False
        if assessment.disposition is _SourceCaptureDisposition.NEW_CAPTURE:
            pending_captures.append(
                _PendingSourceCapture(
                    logical_path=logical_path,
                    payload=payload,
                    metadata={
                        "schema_version": SOURCE_LIBRARY_SCHEMA_VERSION,
                        "source_url": source_url,
                        "artifact_kind": artifact_kind,
                        "content_type": content_type,
                        "byte_size": len(payload),
                        **metadata,
                    },
                )
            )
        return True

    try:
        projects = build_archive_project_catalog()
        for project in projects:
            if not acquire(
                source_root
                / "projects"
                / project.project_accession
                / "archive_metadata.html",
                project.metadata_url,
                artifact_kind="archive_metadata_html",
                metadata={"project_accession": project.project_accession},
            ):
                continue
            for asset in _project_remote_assets(project.project_accession):
                acquire(
                    source_root / asset.relative_path,
                    asset.source_url,
                    artifact_kind=asset.artifact_kind,
                    metadata={
                        "project_accession": project.project_accession,
                        **_official_source_receipt_metadata(
                            asset, retrieved_at_utc=retrieved_at_utc
                        ),
                    },
                )
        for doi, spec in _paper_source_specs().items():
            for asset in _expand_remote_assets(spec, projects):
                acquire(
                    source_root / asset.relative_path,
                    asset.source_url,
                    artifact_kind=asset.artifact_kind,
                    metadata={
                        "paper_doi": doi,
                        **_official_source_receipt_metadata(
                            asset, retrieved_at_utc=retrieved_at_utc
                        ),
                    },
                )
        if refusal_paths:
            receipts.finish("refused")
            relative_paths = sorted(
                str(path.relative_to(output_root)) for path in refusal_paths
            )
            raise ValueError(
                "aDNA source refresh refused capture(s): " + ", ".join(relative_paths)
            )
        try:
            _publish_source_captures(output_root, pending_captures)
        except Exception:
            receipts.finish("failed")
            raise
        return receipts.finish("published" if pending_captures else "no_new_captures")
    except (KeyboardInterrupt, SystemExit):
        # Individual attempt receipts remain authoritative if this checkpoint fails.
        with suppress(OSError):
            receipts.finish("in_progress")
        raise
    finally:
        _clear_source_library_caches()


def _assess_downloaded_source_capture(
    *,
    output_root: Path,
    logical_path: Path,
    source_url: str,
    payload: bytes,
    content_type: str,
) -> _SourceCaptureAssessment:
    refusal_reason = _http_success_refusal_reason(payload, content_type)
    if refusal_reason is None:
        refusal_reason = _xml_capture_refusal_reason(
            logical_path=logical_path,
            payload=payload,
            content_type=content_type,
        )
    if refusal_reason is not None:
        refusal_path = _write_source_capture_refusal(
            output_root=output_root,
            logical_path=logical_path,
            source_url=source_url,
            payload=payload,
            content_type=content_type,
            reason_code=refusal_reason,
        )
        return _SourceCaptureAssessment(
            disposition=_SourceCaptureDisposition.REFUSED,
            refusal_path=refusal_path,
        )
    if source_artifact_exists(logical_path):
        existing_payload = read_source_artifact_bytes(logical_path)
        if existing_payload == payload:
            receipt_refusal = _official_source_receipt_refusal_reason(
                output_root=output_root,
                logical_path=logical_path,
            )
            if receipt_refusal is not None:
                refusal_path = _write_source_capture_refusal(
                    output_root=output_root,
                    logical_path=logical_path,
                    source_url=source_url,
                    payload=payload,
                    content_type=content_type,
                    reason_code=receipt_refusal,
                )
                return _SourceCaptureAssessment(
                    disposition=_SourceCaptureDisposition.REFUSED,
                    refusal_path=refusal_path,
                )
            return _SourceCaptureAssessment(
                disposition=_SourceCaptureDisposition.IDENTICAL_EXISTING
            )
        stored_path = resolve_source_artifact_path(logical_path)
        exc = SourceArtifactContentDriftError(
            logical_path=logical_path,
            stored_path=stored_path,
            existing_payload=existing_payload,
            candidate_payload=payload,
        )
        refusal_path = _write_source_capture_refusal(
            output_root=output_root,
            logical_path=logical_path,
            source_url=source_url,
            payload=payload,
            content_type=content_type,
            reason_code="content_drift",
            existing_sha256=exc.existing_sha256,
            existing_byte_size=exc.existing_byte_size,
            stored_path=exc.stored_path,
        )
        return _SourceCaptureAssessment(
            disposition=_SourceCaptureDisposition.REFUSED,
            refusal_path=refusal_path,
        )
    return _SourceCaptureAssessment(disposition=_SourceCaptureDisposition.NEW_CAPTURE)


def _publish_source_captures(
    output_root: Path, pending_captures: list[_PendingSourceCapture]
) -> None:
    captures_by_path: dict[Path, _PendingSourceCapture] = {}
    for pending in pending_captures:
        previous = captures_by_path.get(pending.logical_path)
        if previous is not None and previous != pending:
            raise ValueError(
                f"Conflicting aDNA refresh candidates for {pending.logical_path}"
            )
        captures_by_path[pending.logical_path] = pending
    for pending in captures_by_path.values():
        stored_path = write_source_artifact_bytes(pending.logical_path, pending.payload)
        metadata = {
            **pending.metadata,
            "content_sha256": hashlib.sha256(pending.payload).hexdigest(),
            "storage_byte_size": stored_path.stat().st_size,
            "storage_sha256": hashlib.sha256(stored_path.read_bytes()).hexdigest(),
            "storage_path": str(stored_path.relative_to(output_root)),
            "content_encoding": "gzip" if stored_path.suffix == ".gz" else None,
        }
        write_json(
            pending.logical_path.with_suffix(
                pending.logical_path.suffix + ".metadata.json"
            ),
            metadata,
        )


def _http_success_refusal_reason(payload: bytes, content_type: str) -> str | None:
    if not payload:
        return "empty_http_success_payload"
    head = payload[:262_144].lstrip().lower()
    looks_like_html = "text/html" in content_type.lower() or head.startswith(
        (b"<!doctype html", b"<html")
    )
    if not looks_like_html:
        return None
    markers = (
        b"<title>access denied",
        b"<h1>access denied",
        b"<title>attention required",
        b"<title>bad gateway",
        b"<title>service unavailable",
        b"cf-chl-captcha",
        b"cf-error-details",
        b"google.com/recaptcha/challengepage",
        b"recaptchachallengepageui",
        b"cookies must be enabled",
        b"the request could not be satisfied",
    )
    if any(marker in head for marker in markers):
        return "http_success_block_or_error_page"
    return None


def _xml_capture_refusal_reason(
    *, logical_path: Path, payload: bytes, content_type: str
) -> str | None:
    if logical_path.suffix.casefold() != ".xml":
        return None
    if "xml" not in content_type.casefold():
        return "xml_source_returned_non_xml_media_type"
    is_article = logical_path.name == "article_full_text.xml"
    try:
        root = parse_hardened_xml(
            payload,
            permit_pinned_jats_doctype=is_article,
        )
    except UnsafeXmlSourceError:
        return "unsafe_xml_source_payload"
    except ET.ParseError:
        return "malformed_xml_source_payload"
    if "/ena_samples/" in logical_path.as_posix() and root.tag != "SAMPLE_SET":
        return "ena_sample_source_root_mismatch"
    if is_article and root.tag != "article":
        return "article_full_text_source_root_mismatch"
    path_text = logical_path.as_posix()
    if "/projects/PRJEB59481/ena_samples/" in path_text and logical_path.name.endswith(
        ".xml"
    ):
        try:
            from bijux_pollenomics.adna.projects.sample_master.tables.baltic_sheep.official_evidence import (
                parse_baltic_sheep_ena_sample,
            )

            parse_baltic_sheep_ena_sample(
                payload,
                source_path=path_text,
                expected_accession=logical_path.stem,
            )
        except ValueError:
            return "ena_sample_source_semantic_mismatch"
    if "/projects/PRJEB41594/ena_samples/" in path_text:
        try:
            from bijux_pollenomics.adna.projects.sample_master.tables.obishir_sheep import (
                parse_obishir_ena_sample,
            )

            parse_obishir_ena_sample(payload, accession=logical_path.stem)
        except ValueError:
            return "ena_sample_source_semantic_mismatch"
    if (
        "/papers/10.1093-gbe-evae114/" in path_text
        and logical_path.name == "article_full_text.xml"
    ):
        try:
            from bijux_pollenomics.adna.projects.sample_master.tables.baltic_sheep.official_evidence import (
                parse_baltic_sheep_article_chronology,
            )

            parse_baltic_sheep_article_chronology(payload, source_path=path_text)
        except ValueError:
            return "article_full_text_source_semantic_mismatch"
    return None


def _official_source_receipt_refusal_reason(
    *, output_root: Path, logical_path: Path
) -> str | None:
    path_text = logical_path.as_posix()
    is_baltic_ena = "/projects/PRJEB59481/ena_samples/" in path_text
    is_baltic_article = (
        "/papers/10.1093-gbe-evae114/" in path_text
        and logical_path.name == "article_full_text.xml"
    )
    if not is_baltic_ena and not is_baltic_article:
        return None
    try:
        repository_path = f"data/{logical_path.relative_to(output_root)}"
        from bijux_pollenomics.adna.projects.sample_master.tables.baltic_sheep.official_evidence import (
            read_receipted_baltic_sheep_official_source,
        )

        read_receipted_baltic_sheep_official_source(
            output_root, repository_path=repository_path
        )
    except (OSError, ValueError):
        return "official_source_receipt_mismatch"
    return None


def _write_source_capture_refusal(
    *,
    output_root: Path,
    logical_path: Path,
    source_url: str,
    payload: bytes,
    content_type: str,
    reason_code: str,
    existing_sha256: str | None = None,
    existing_byte_size: int | None = None,
    stored_path: Path | None = None,
) -> Path:
    candidate_sha256 = hashlib.sha256(payload).hexdigest()
    if source_artifact_exists(logical_path) and existing_sha256 is None:
        existing_payload = read_source_artifact_bytes(logical_path)
        existing_sha256 = hashlib.sha256(existing_payload).hexdigest()
        existing_byte_size = len(existing_payload)
        stored_path = resolve_source_artifact_path(logical_path)
    refusal_path = logical_path.with_suffix(
        logical_path.suffix + f".capture-refusal-{candidate_sha256}.json"
    )
    record = {
        "schema_version": _CAPTURE_REFUSAL_SCHEMA_VERSION,
        "status": "refused",
        "reason_code": reason_code,
        "source_url": source_url,
        "logical_path": str(logical_path.relative_to(output_root)),
        "content_type": content_type,
        "candidate_sha256": candidate_sha256,
        "candidate_byte_size": len(payload),
        "existing_sha256": existing_sha256,
        "existing_byte_size": existing_byte_size,
        "existing_storage_path": (
            str(stored_path.relative_to(output_root))
            if stored_path is not None
            else None
        ),
    }
    record_bytes = json.dumps(record, indent=2, ensure_ascii=False).encode("utf-8")
    try:
        write_source_artifact_bytes(
            refusal_path,
            record_bytes,
            compress_html=False,
        )
    except SourceArtifactContentDriftError as exc:
        raise FileExistsError(
            f"Non-identical aDNA source refusal exists: {refusal_path}"
        ) from exc
    return refusal_path


def _download_url(url: str) -> tuple[bytes, str]:
    try:
        parsed_source = urlparse(url)
    except ValueError as error:
        raise SourceTransportPolicyError("invalid_source_url") from error
    nva_link = (
        parsed_source.hostname == "api.nva.unit.no"
        and "/filelink/" in parsed_source.path
    )
    if nva_link:
        try:
            port = parsed_source.port
        except ValueError as exc:
            raise SourceTransportPolicyError("nva_api_identity_mismatch") from exc
        if (
            parsed_source.scheme != "https"
            or port not in (None, 443)
            or parsed_source.username is not None
            or parsed_source.password is not None
        ):
            raise SourceTransportPolicyError("nva_api_identity_mismatch")
    payload, content_type = download_source(
        url, user_agent=_USER_AGENT, exact_path=nva_link
    )
    if nva_link:
        try:
            record = json.loads(payload)
        except ValueError as exc:
            raise SourceTransportPolicyError("invalid_nva_link_response") from exc
        file_identifier = urlparse(url).path.rsplit("/", 1)[-1]
        if (
            not isinstance(record, dict)
            or not file_identifier
            or record.get("type") != "PresignedUriResponse"
            or record.get("fileIdentifier") != file_identifier
        ):
            raise SourceTransportPolicyError("nva_file_identity_mismatch")
        signed_url = record.get("id")
        if not isinstance(signed_url, str):
            raise SourceTransportPolicyError("nva_missing_download_url")
        try:
            parsed = urlparse(signed_url)
            port = parsed.port
        except ValueError as exc:
            raise SourceTransportPolicyError("nva_storage_identity_mismatch") from exc
        if (
            parsed.scheme != "https"
            or parsed.hostname
            != "nva-resource-storage-755923822223.s3.eu-west-1.amazonaws.com"
            or port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path != f"/{file_identifier}"
        ):
            raise SourceTransportPolicyError("nva_storage_identity_mismatch")
        payload, content_type = download_source(
            signed_url, user_agent=_USER_AGENT, exact_path=True
        )
        if not payload.startswith(b"%PDF-"):
            raise SourceTransportPolicyError("nva_non_pdf_response")
    return payload, content_type
