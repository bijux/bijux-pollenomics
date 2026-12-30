"""Finite downloads from declared animal source-library origins."""

from __future__ import annotations

from http.client import HTTPMessage, IncompleteRead
from typing import IO, ClassVar, NoReturn
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from bijux_pollenomics.core.http import (
    BINARY_MAX_BYTES,
    _read_binary,
    validate_http_url,
)

_SourceIdentity = tuple[str, str, int, str]
_REDIRECT_CODES = frozenset({301, 302, 303, 307, 308})
_MAX_REDIRECTS = 5
_SOCKET_TIMEOUT = 60


class SourceTransportPolicyError(ValueError):
    """A declared source could not be accessed under the transport policy."""

    _REASONS: ClassVar[frozenset[str]] = frozenset(
        {
            "invalid_source_url",
            "invalid_redirect_url",
            "redirect_outside_declared_source",
            "redirect_limit",
            "response_body_refused",
            "response_size_limit",
            "response_identity_mismatch",
            "nva_api_identity_mismatch",
            "invalid_nva_link_response",
            "nva_file_identity_mismatch",
            "nva_missing_download_url",
            "nva_storage_identity_mismatch",
            "nva_non_pdf_response",
        }
    )

    def __init__(self, reason: str) -> None:
        self.reason = reason if reason in self._REASONS else "transport_policy_refused"
        super().__init__(self.reason)


class _NoRedirects(HTTPRedirectHandler):
    def http_error_302(
        self, req: Request, fp: IO[bytes], code: int, msg: str, headers: HTTPMessage
    ) -> NoReturn:
        """Leave the redirect body and location handling to the acquisition policy."""
        raise HTTPError(req.full_url, code, msg, headers, fp)

    http_error_301 = http_error_302
    http_error_303 = http_error_302
    http_error_307 = http_error_302
    http_error_308 = http_error_302


def _identity(url: str, *, refusal: str) -> _SourceIdentity:
    try:
        validate_http_url(url)
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        raise SourceTransportPolicyError(refusal) from None
    if (
        parsed.username is not None
        or parsed.password is not None
        or not parsed.hostname
        or port == 0
        or any(character.isspace() or ord(character) < 32 for character in url)
    ):
        raise SourceTransportPolicyError(refusal)
    return (
        parsed.scheme,
        parsed.hostname,
        port or (443 if parsed.scheme == "https" else 80),
        parsed.path,
    )


def _redirect_destination(
    response: HTTPError, current: str, *, exact_path: bool
) -> str:
    locations = response.headers.get_all("Location", [])
    if len(locations) != 1 or not locations[0].strip():
        raise SourceTransportPolicyError("invalid_redirect_url")
    try:
        destination = urljoin(current, locations[0])
    except ValueError as error:
        raise SourceTransportPolicyError("invalid_redirect_url") from error
    scheme, host, port, path = _identity(destination, refusal="invalid_redirect_url")
    source_scheme, source_host, source_port, source_path = _identity(
        current, refusal="invalid_source_url"
    )
    same_origin = (scheme, host, port) == (source_scheme, source_host, source_port)
    secure_upgrade = (source_scheme, source_port, scheme, port) == (
        "http",
        80,
        "https",
        443,
    ) and host == source_host
    if not (same_origin or secure_upgrade) or (exact_path and path != source_path):
        raise SourceTransportPolicyError("redirect_outside_declared_source")
    return destination


def download_source(
    url: str, *, user_agent: str, exact_path: bool = False
) -> tuple[bytes, str]:
    """Read bounded bytes from a qualified source without unverified TLS retries."""
    requested = _identity(url, refusal="invalid_source_url")
    opener = build_opener(_NoRedirects())
    for hop in range(_MAX_REDIRECTS + 1):
        try:
            response = opener.open(
                Request(url, headers={"User-Agent": user_agent}),
                timeout=_SOCKET_TIMEOUT,
            )
        except HTTPError as error:
            with error:
                if error.code not in _REDIRECT_CODES:
                    raise
                if hop == _MAX_REDIRECTS:
                    raise SourceTransportPolicyError("redirect_limit") from error
                url = _redirect_destination(error, url, exact_path=exact_path)
                requested = _identity(url, refusal="invalid_redirect_url")
            continue
        with response:
            observed = _identity(
                response.geturl(), refusal="response_identity_mismatch"
            )
            if observed[:3] != requested[:3] or (
                exact_path and observed[3] != requested[3]
            ):
                raise SourceTransportPolicyError("response_identity_mismatch")
            try:
                payload = _read_binary(response, max_bytes=BINARY_MAX_BYTES)
            except (IncompleteRead, ValueError) as error:
                raise SourceTransportPolicyError("response_body_refused") from error
            return payload, response.headers.get(
                "Content-Type", "application/octet-stream"
            )
    raise SourceTransportPolicyError("redirect_limit")
