"""Source acquisition enforces finite transfers and redirect ownership."""

from __future__ import annotations

from http.client import HTTPMessage
from io import BytesIO
import json
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest

from bijux_pollenomics.adna.sources.library import acquisition, transport
from bijux_pollenomics.adna.sources.library.transport import SourceTransportPolicyError


class _Response(BytesIO):
    def __init__(self, url: str, body: bytes, headers: dict[str, str] | None = None):
        super().__init__(body)
        self.url = url
        self.headers = headers or {"Content-Type": "application/pdf"}

    def geturl(self) -> str:
        return self.url


def _mock_responses(
    monkeypatch: pytest.MonkeyPatch, responses: list[_Response | HTTPError]
) -> list[str]:
    requested: list[str] = []

    class Opener:
        def open(self, request: Request, *, timeout: int) -> _Response:
            requested.append(request.full_url)
            assert timeout == 60
            response = responses.pop(0)
            if isinstance(response, HTTPError):
                raise response
            return response

    monkeypatch.setattr(transport, "build_opener", lambda _redirects: Opener())
    return requested


def test_same_source_read_is_bounded_and_preserves_content_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(transport, "BINARY_MAX_BYTES", 8)
    _mock_responses(
        monkeypatch, [_Response("https://example.test/article", b"12345678")]
    )
    assert transport.download_source(
        "https://example.test/article", user_agent="test"
    ) == (b"12345678", "application/pdf")
    _mock_responses(
        monkeypatch, [_Response("https://example.test/article", b"123456789")]
    )
    with pytest.raises(SourceTransportPolicyError, match="response_body_refused"):
        transport.download_source("https://example.test/article", user_agent="test")
    _mock_responses(
        monkeypatch,
        [_Response("https://example.test/article", b"", {"Content-Length": "9"})],
    )
    with pytest.raises(SourceTransportPolicyError, match="response_body_refused"):
        transport.download_source("https://example.test/article", user_agent="test")


def _redirect(source: str, target: str) -> HTTPError:
    class UnreadBody(BytesIO):
        def read(self, size: int | None = -1, /) -> bytes:
            raise AssertionError("redirect body must remain unread")

    headers = HTTPMessage()
    headers["Location"] = target
    return HTTPError(source, 302, "Found", headers, UnreadBody(b"redirect metadata"))


def test_redirect_response_is_returned_to_policy_without_a_body_read() -> None:
    initial = "https://source.test/document"
    redirect = _redirect(initial, "/edition/document")
    assert isinstance(redirect.headers, HTTPMessage)
    with redirect, pytest.raises(HTTPError) as failure:
        transport._NoRedirects().http_error_302(
            Request(initial), redirect.fp, 302, "Found", redirect.headers
        )
    assert failure.value.code == 302
    assert failure.value.headers["Location"] == "/edition/document"


@pytest.mark.parametrize(
    "target",
    [
        "https://another.test/document",
        "http://source.test/document",
        "https://source.test:444/document",
    ],
)
def test_redirect_policy_refuses_unqualified_destinations(
    monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    initial = "https://source.test/document"
    requested = _mock_responses(monkeypatch, [_redirect(initial, target)])
    with pytest.raises(
        SourceTransportPolicyError, match="redirect_outside_declared_source"
    ):
        transport.download_source(initial, user_agent="test")
    assert requested == [initial]


def test_qualified_redirect_retains_own_origin_and_leaves_body_unread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial = "http://source.test/document"
    upgraded = "https://source.test/document"
    final = "https://source.test/edition/document"
    requested = _mock_responses(
        monkeypatch,
        [
            _redirect(initial, upgraded),
            _redirect(upgraded, "/edition/document"),
            _Response(final, b"source record"),
        ],
    )
    assert transport.download_source(initial, user_agent="test") == (
        b"source record",
        "application/pdf",
    )
    assert requested == [initial, upgraded, final]


def test_request_after_secure_upgrade_retains_https(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial = "http://source.test/document"
    upgraded = "https://source.test/document"
    requested = _mock_responses(
        monkeypatch,
        [
            _redirect(initial, upgraded),
            _redirect(upgraded, initial),
        ],
    )
    with pytest.raises(
        SourceTransportPolicyError, match="redirect_outside_declared_source"
    ):
        transport.download_source(initial, user_agent="test")
    assert requested == [initial, upgraded]


def test_final_response_is_checked_before_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial = "https://source.test/document"
    _mock_responses(monkeypatch, [_Response("https://other.test/document", b"data")])
    with pytest.raises(SourceTransportPolicyError, match="response_identity_mismatch"):
        transport.download_source(initial, user_agent="test")


def test_exact_path_member_retains_its_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial = "https://source.test/material/member"
    _mock_responses(monkeypatch, [_redirect(initial, "/material/other")])
    with pytest.raises(
        SourceTransportPolicyError, match="redirect_outside_declared_source"
    ):
        transport.download_source(initial, user_agent="test", exact_path=True)


def test_same_origin_redirect_loop_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    initial = "https://source.test/document"
    requested = _mock_responses(
        monkeypatch, [_redirect(initial, initial) for _ in range(6)]
    )
    with pytest.raises(SourceTransportPolicyError, match="redirect_limit"):
        transport.download_source(initial, user_agent="test")
    assert requested == [initial] * 6


def test_nva_link_identity_and_pdf_are_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    source = "https://api.nva.unit.no/filelink/id-1"
    storage = "https://nva-resource-storage-755923822223.s3.eu-west-1.amazonaws.com/id-1?signature=secret"
    observed: list[tuple[str, bool]] = []

    def download(url: str, *, user_agent: str, exact_path: bool) -> tuple[bytes, str]:
        observed.append((url, exact_path))
        if url == source:
            return json.dumps(
                {
                    "type": "PresignedUriResponse",
                    "fileIdentifier": "id-1",
                    "id": storage,
                }
            ).encode(), "application/json"
        assert url == storage
        return b"%PDF-1.7 evidence", "application/pdf"

    monkeypatch.setattr(acquisition, "download_source", download)
    assert acquisition._download_url(source)[0].startswith(b"%PDF-")
    assert observed == [(source, True), (storage, True)]


@pytest.mark.parametrize(
    "record",
    [
        {
            "type": "PresignedUriResponse",
            "fileIdentifier": "id-2",
            "id": "https://example.test/id-1",
        },
        {
            "type": "PresignedUriResponse",
            "fileIdentifier": "id-1",
            "id": "https://example.test/id-1",
        },
        {
            "type": "PresignedUriResponse",
            "fileIdentifier": "id-1",
            "id": "http://nva-resource-storage-755923822223.s3.eu-west-1.amazonaws.com/id-1",
        },
        {
            "type": "PresignedUriResponse",
            "fileIdentifier": "id-1",
            "id": "https://nva-resource-storage-755923822223.s3.eu-west-1.amazonaws.com:444/id-1",
        },
        {
            "type": "PresignedUriResponse",
            "fileIdentifier": "id-1",
            "id": "https://user@nva-resource-storage-755923822223.s3.eu-west-1.amazonaws.com/id-1",
        },
    ],
)
def test_nva_identity_mismatches_refuse_before_storage_request(
    monkeypatch: pytest.MonkeyPatch, record: dict[str, str]
) -> None:
    calls = []

    def download(url: str, *, user_agent: str, exact_path: bool) -> tuple[bytes, str]:
        calls.append(url)
        return json.dumps(record).encode(), "application/json"

    monkeypatch.setattr(acquisition, "download_source", download)
    with pytest.raises(SourceTransportPolicyError):
        acquisition._download_url("https://api.nva.unit.no/filelink/id-1")
    assert len(calls) == 1


def test_nva_api_requires_https_before_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def unreachable(*args: object, **kwargs: object) -> None:
        raise AssertionError("network operation must not be attempted")

    monkeypatch.setattr(acquisition, "download_source", unreachable)
    with pytest.raises(SourceTransportPolicyError, match="nva_api_identity_mismatch"):
        acquisition._download_url("http://api.nva.unit.no/filelink/id-1")


def test_certificate_failure_never_switches_to_insecure_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Opener:
        def open(self, request: Request, *, timeout: int) -> _Response:
            raise URLError(ssl.SSLCertVerificationError("certificate unavailable"))

    monkeypatch.setenv("BIJUX_POLLENOMICS_ALLOW_INSECURE_TLS", "1")
    monkeypatch.setattr(transport, "build_opener", lambda _redirects: Opener())
    with pytest.raises(URLError):
        transport.download_source("https://source.test/file", user_agent="test")
