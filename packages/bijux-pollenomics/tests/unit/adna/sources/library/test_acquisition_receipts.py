"""Retain each acquisition outcome independently of capture publication."""

from dataclasses import replace
from http.client import HTTPMessage, IncompleteRead
import json
from pathlib import Path
from urllib.error import HTTPError

import pytest

from bijux_pollenomics.adna.sources.library import acquisition, refresh_source_library
from bijux_pollenomics.adna.sources.library.receipts.acquisition import (
    AcquisitionReceipts,
)
from bijux_pollenomics.adna.sources.library.transport import SourceTransportPolicyError
from bijux_pollenomics.adna.workflow.paths import adna_root

from .fixtures import _bounded_paper_spec


@pytest.fixture
def bounded_sources(monkeypatch: pytest.MonkeyPatch):
    spec = _bounded_paper_spec()
    monkeypatch.setattr(acquisition, "build_archive_project_catalog", lambda: ())
    monkeypatch.setattr(acquisition, "_paper_source_specs", lambda: {spec.doi: spec})
    return spec


def _read_attempts(run: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(run.glob("attempt-*.json"))]


def test_all_unavailable_records_every_provider_without_secret_details(
    tmp_path: Path,
    bounded_sources,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []

    def unavailable(url: str) -> tuple[bytes, str]:
        calls.append(url)
        raise HTTPError(url, 503, "credentials=private-secret", HTTPMessage(), None)

    monkeypatch.chdir(tmp_path)
    report = refresh_source_library(Path("data"), downloader=unavailable)
    run = tmp_path / "data" / report["receipt_path"]
    records = _read_attempts(run.parent)
    assert len(records) == len(calls) > 1
    assert report["outcomes"] == {
        "attempted": 0,
        "succeeded": 0,
        "refused": 0,
        "unavailable": len(calls),
    }
    assert report["capture_publication_status"] == "no_new_captures"
    assert json.loads(run.read_text()) == report
    assert {row["provider_host"] for row in records} == {
        "api.crossref.org",
        "example.test",
    }
    assert all(
        row["diagnostic"] == "http_error" and row["http_status"] == 503
        for row in records
    )
    assert all("private-secret" not in p.read_text() for p in run.parent.glob("*.json"))


def test_partial_success_then_retained_capture(tmp_path: Path, bounded_sources) -> None:
    def downloader(url: str) -> tuple[bytes, str]:
        if "crossref" in url:
            raise TimeoutError("private details")
        return b"<html><body>valid evidence</body></html>", "text/html"

    initial = refresh_source_library(tmp_path, downloader=downloader)
    repeated = refresh_source_library(tmp_path, downloader=downloader)
    assert initial["capture_publication_status"] == "published"
    assert repeated["capture_publication_status"] == "no_new_captures"
    assert initial["receipt_path"] != repeated["receipt_path"]
    for report, expected in (
        (initial, "new_capture"),
        (repeated, "identical_existing"),
    ):
        assert report["outcomes"]["succeeded"] == report["outcomes"]["unavailable"] == 1
        records = _read_attempts((tmp_path / report["receipt_path"]).parent)
        success = next(row for row in records if row["outcome"] == "succeeded")
        assert success["diagnostic"] == expected
        assert success["response_sha256"]


@pytest.mark.parametrize("interruption", [KeyboardInterrupt, SystemExit])
def test_interruption_retains_inflight_attempt_and_duplicate_url_owners(
    tmp_path: Path,
    bounded_sources,
    monkeypatch: pytest.MonkeyPatch,
    interruption: type[BaseException],
) -> None:
    original = acquisition._expand_remote_assets

    def duplicate(spec, projects):
        asset = next(
            asset
            for asset in original(spec, projects)
            if "example.test" in asset.source_url
        )
        return [
            asset,
            replace(
                asset,
                relative_path=str(Path(asset.relative_path).with_name("other.html")),
            ),
        ]

    monkeypatch.setattr(acquisition, "_expand_remote_assets", duplicate)
    calls = 0

    def interrupted(_url: str) -> tuple[bytes, str]:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise interruption
        return b"<html><body>valid evidence</body></html>", "text/html"

    with pytest.raises(interruption):
        refresh_source_library(tmp_path, downloader=interrupted)
    (run,) = (adna_root(tmp_path) / "source-acquisition-receipts").iterdir()
    first, second = _read_attempts(run)
    assert first["request_sha256"] == second["request_sha256"]
    assert first["logical_path"] != second["logical_path"]
    assert first["outcome"] == "succeeded"
    assert second["outcome"] == "attempted"
    summary = json.loads((run / "summary.json").read_text())
    assert summary["capture_publication_status"] == "in_progress"
    assert summary["attempted_count"] == 2
    assert summary["outcomes"] == {
        "attempted": 1,
        "succeeded": 1,
        "refused": 0,
        "unavailable": 0,
    }
    assert not list(adna_root(tmp_path).rglob("*.html.gz"))


def test_interruption_is_not_masked_when_summary_checkpoint_fails(
    tmp_path: Path, bounded_sources, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_finish = AcquisitionReceipts.finish

    def finish(receipts, status):
        if status == "in_progress" and receipts.counts["attempted"]:
            raise OSError("checkpoint unavailable")
        return original_finish(receipts, status)

    monkeypatch.setattr(AcquisitionReceipts, "finish", finish)

    def interrupted(_url: str) -> tuple[bytes, str]:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        refresh_source_library(tmp_path, downloader=interrupted)
    (run,) = (adna_root(tmp_path) / "source-acquisition-receipts").iterdir()
    (attempt,) = _read_attempts(run)
    assert attempt["outcome"] == "attempted"
    assert not list(adna_root(tmp_path).rglob("*.html.gz"))


def test_refusal_keeps_pending_captures_unpublished(
    tmp_path: Path, bounded_sources
) -> None:
    def downloader(url: str) -> tuple[bytes, str]:
        if "crossref" in url:
            return b'{"message":{"title":["known evidence"]}}', "application/json"
        return (
            b"<html><body>Cookies must be enabled to continue.</body></html>",
            "text/html",
        )

    with pytest.raises(ValueError, match="refused capture"):
        refresh_source_library(tmp_path, downloader=downloader)
    (run,) = (adna_root(tmp_path) / "source-acquisition-receipts").iterdir()
    summary = json.loads((run / "summary.json").read_text())
    assert summary["capture_publication_status"] == "refused"
    assert summary["outcomes"]["refused"] == summary["outcomes"]["succeeded"] == 1
    refused = next(row for row in _read_attempts(run) if row["outcome"] == "refused")
    assert (tmp_path / refused["refusal_path"]).is_file()
    assert not list(adna_root(tmp_path).rglob("*.metadata.json"))


def test_policy_refusal_retains_request_identity_without_publishing(
    tmp_path: Path, bounded_sources: None
) -> None:
    def refused(_url: str) -> tuple[bytes, str]:
        raise SourceTransportPolicyError("redirect_outside_declared_source")

    with pytest.raises(ValueError, match="refused capture"):
        refresh_source_library(tmp_path, downloader=refused)
    (run,) = (adna_root(tmp_path) / "source-acquisition-receipts").iterdir()
    rows = _read_attempts(run)
    assert rows and all(row["outcome"] == "refused" for row in rows)
    assert all(row["transport_policy"] == "caller_managed" for row in rows)
    assert all(row["diagnostic"] == "redirect_outside_declared_source" for row in rows)
    assert all(len(row["request_sha256"]) == 64 for row in rows)
    assert all(row["rights_review"] == "not_established_by_acquisition" for row in rows)
    assert (
        json.loads((run / "summary.json").read_text())["capture_publication_status"]
        == "refused"
    )


def test_caller_managed_incomplete_read_refuses_publication(
    tmp_path: Path, bounded_sources: None
) -> None:
    def incomplete(_url: str) -> tuple[bytes, str]:
        raise IncompleteRead(b"partial", 16)

    with pytest.raises(ValueError, match="refused capture"):
        refresh_source_library(tmp_path, downloader=incomplete)

    (run,) = (adna_root(tmp_path) / "source-acquisition-receipts").iterdir()
    rows = _read_attempts(run)
    assert rows and all(row["outcome"] == "refused" for row in rows)
    assert all(row["diagnostic"] == "response_body_refused" for row in rows)
    assert all(row["transport_policy"] == "caller_managed" for row in rows)
    summary = json.loads((run / "summary.json").read_text())
    assert summary["capture_publication_status"] == "refused"
    assert summary["outcomes"]["attempted"] == 0
    assert not list(adna_root(tmp_path).rglob("*.metadata.json"))


def test_caller_managed_oversized_body_refuses_publication(
    tmp_path: Path, bounded_sources: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(acquisition, "BINARY_MAX_BYTES", 8)

    def oversized(_url: str) -> tuple[bytes, str]:
        return b"123456789", "text/plain"

    with pytest.raises(ValueError, match="refused capture"):
        refresh_source_library(tmp_path, downloader=oversized)

    (run,) = (adna_root(tmp_path) / "source-acquisition-receipts").iterdir()
    rows = _read_attempts(run)
    assert rows and all(row["outcome"] == "refused" for row in rows)
    assert all(row["diagnostic"] == "response_size_limit" for row in rows)
    assert all(row["transport_policy"] == "caller_managed" for row in rows)
    assert not list(adna_root(tmp_path).rglob("*.metadata.json"))


def test_receipt_records_rights_claim_without_secret_url(tmp_path: Path) -> None:
    receipts = AcquisitionReceipts(tmp_path, "2026-01-01T00:00:00Z")
    path, row = receipts.start(
        tmp_path / "article.pdf",
        "https://source.test/file?signature=private-secret",
        transport_policy="built_in",
        metadata={
            "license_name": "CC BY 4.0",
            "license_url": "https://example.test/terms",
        },
    )
    assert row["transport_policy"] == "built_in"
    assert row["source_rights_claims"] == {
        "license_name": "CC BY 4.0",
        "license_url": "https://example.test/terms",
    }
    assert row["rights_review"] == "not_established_by_acquisition"
    assert "private-secret" not in path.read_text()
