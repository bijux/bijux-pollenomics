"""Finite HTTP transfers with explicit TLS and retry policies."""

from __future__ import annotations

from http.client import HTTPResponse, IncompleteRead
import json
import math
import os
import ssl
import time
from typing import BinaryIO
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from .errors.cleanup import add_cleanup_note

INSECURE_TLS_ENV_VAR = "BIJUX_POLLENOMICS_ALLOW_INSECURE_TLS"
HTTP_REQUEST_RETRIES = 3
BINARY_MAX_BYTES = 32 * 1024 * 1024
BINARY_SOCKET_TIMEOUT = 30.0
TEXT_MAX_BYTES = 32 * 1024 * 1024
TEXT_SOCKET_TIMEOUT = 30.0
ALLOWED_URL_SCHEMES = frozenset({"http", "https"})


def allow_insecure_tls_fallback() -> bool:
    """Return whether network fetches may retry with TLS verification disabled."""
    return os.getenv(INSECURE_TLS_ENV_VAR, "").strip().casefold() in {
        "1",
        "true",
        "yes",
        "on",
    }


def should_retry_insecure_tls(error: URLError) -> bool:
    """Return whether a failed request should retry with an unverified TLS context."""
    return isinstance(error.reason, ssl.SSLCertVerificationError)


def should_retry_transient_network_error(error: Exception) -> bool:
    """Return whether one transport failure is likely to succeed on a later attempt."""
    return isinstance(error, (TimeoutError, URLError))


def validate_http_url(url: str) -> None:
    """Reject unexpected URL schemes before handing a request to urllib."""
    parsed = urlparse(url)
    if parsed.scheme not in ALLOWED_URL_SCHEMES or not parsed.netloc:
        raise ValueError(f"Unsupported URL for network fetch: {url}")


def build_ssl_context(*, insecure: bool) -> ssl.SSLContext | None:
    """Create an SSL context only when an insecure TLS retry is explicitly enabled."""
    if not insecure:
        return None
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def fetch_json(
    url: str,
    params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    insecure: bool = False,
    timeout: float | None = None,
    *,
    max_bytes: int = TEXT_MAX_BYTES,
) -> object:
    """Decode JSON only after a finite byte transfer and socket timeout."""
    return json.loads(
        fetch_text(
            url,
            params=params,
            headers=headers,
            insecure=insecure,
            timeout=timeout,
            max_bytes=max_bytes,
        )
    )


def fetch_text(
    url: str,
    params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    insecure: bool = False,
    timeout: float | None = None,
    *,
    max_bytes: int = TEXT_MAX_BYTES,
) -> str:
    """Decode UTF-8 after a bounded transfer; None uses a finite socket timeout."""
    return _fetch_text(
        url,
        params,
        headers,
        insecure,
        timeout,
        max_bytes=max_bytes,
        max_attempts=HTTP_REQUEST_RETRIES,
    )


def fetch_text_once(
    url: str,
    params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    insecure: bool = False,
    timeout: float | None = None,
    *,
    max_bytes: int = TEXT_MAX_BYTES,
) -> str:
    """Make one bounded request; the caller owns retries and TLS transitions.

    TLS verification remains enabled unless the caller explicitly opts out.
    """
    return _fetch_text(
        url,
        params,
        headers,
        insecure,
        timeout,
        max_bytes=max_bytes,
        max_attempts=1,
    )


def _fetch_text(
    url: str,
    params: dict[str, str] | None,
    headers: dict[str, str] | None,
    insecure: bool,
    timeout: float | None,
    *,
    max_bytes: int,
    max_attempts: int,
) -> str:
    if params:
        query = urlencode(params)
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}{query}"
    validate_http_url(url)
    request = Request(url, headers=headers or {})
    return fetch_url_bytes(
        request,
        insecure=insecure,
        timeout=timeout,
        max_bytes=max_bytes,
        max_attempts=max_attempts,
    ).decode("utf-8")


def fetch_binary(
    url: str,
    headers: dict[str, str] | None = None,
    insecure: bool = False,
    *,
    max_bytes: int = BINARY_MAX_BYTES,
    timeout: float = BINARY_SOCKET_TIMEOUT,
) -> bytes:
    """Fetch bounded bytes with at most three attempts and a socket timeout.

    The timeout applies to socket operations, not the complete download. Larger
    sources require an explicit byte limit. Browser and authorized certificate
    retries share the same attempt budget as transient network failures.
    """
    validate_http_url(url)
    if type(insecure) is not bool:
        raise ValueError("insecure must be a boolean")
    if type(max_bytes) is not int or max_bytes <= 0:
        raise ValueError("max_bytes must be a positive integer")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise ValueError("timeout must be positive and finite")
    try:
        socket_timeout = float(timeout)
    except (ValueError, OverflowError) as error:
        raise ValueError("timeout must be positive and finite") from error
    if not math.isfinite(socket_timeout) or socket_timeout <= 0:
        raise ValueError("timeout must be positive and finite")
    request = Request(url, headers=headers or {})
    context = build_ssl_context(insecure=insecure)
    browser_retry = False
    for attempt in range(HTTP_REQUEST_RETRIES):
        try:
            manager = urlopen(request, context=context, timeout=socket_timeout)  # nosec B310
            response = manager.__enter__()
            try:
                payload = _read_binary(response, max_bytes=max_bytes)
            except BaseException as primary:
                try:
                    manager.__exit__(type(primary), primary, primary.__traceback__)
                except BaseException as close_error:

                    def response_close_note(
                        error: BaseException = close_error,
                    ) -> str:
                        return f"HTTP response close failed: {error}"

                    add_cleanup_note(primary, response_close_note)
                raise
        except HTTPError as error:
            try:
                error.close()
            except Exception as close_error:

                def http_error_close_note(error: Exception = close_error) -> str:
                    return f"HTTP error response close failed: {error}"

                add_cleanup_note(error, http_error_close_note)
            if (
                error.code != 403
                or browser_retry
                or attempt + 1 >= HTTP_REQUEST_RETRIES
            ):
                raise
            fallback_headers = dict(request.header_items())
            fallback_headers.setdefault("User-agent", "Mozilla/5.0")
            request = Request(url, headers=fallback_headers)
            browser_retry = True
        except URLError as error:
            if should_retry_insecure_tls(error):
                if (
                    insecure
                    or not allow_insecure_tls_fallback()
                    or attempt + 1 >= HTTP_REQUEST_RETRIES
                ):
                    raise
                context = build_ssl_context(insecure=True)
                insecure = True
                continue
            if attempt + 1 >= HTTP_REQUEST_RETRIES:
                raise
            time.sleep(float(attempt + 1))
        except TimeoutError:
            if attempt + 1 >= HTTP_REQUEST_RETRIES:
                raise
            time.sleep(float(attempt + 1))
        else:
            manager.__exit__(None, None, None)
            return payload
    raise RuntimeError("HTTP binary request completed without returning bytes")


def _native_body_length(response: HTTPResponse, *, max_bytes: int) -> int | None:
    """Reconcile repeated native lengths without overriding framing precedence."""
    if (
        getattr(response, "_method", None) == "HEAD"
        or 100 <= response.status < 200
        or response.status in {204, 304}
    ):
        return response.length
    transfer = response.headers.get_all("Transfer-Encoding", [])
    if transfer:
        if (
            len(transfer) != 1
            or transfer[0].strip(" \t").casefold() != "chunked"
            or not response.chunked
        ):
            raise ValueError("HTTP response has unsupported Transfer-Encoding framing")
        return response.length
    canonical: str | None = None
    for field in response.headers.get_all("Content-Length", []):
        for item in field.split(","):
            digits = item.strip(" \t")
            if not digits or not digits.isascii() or not digits.isdecimal():
                raise ValueError("HTTP response has invalid Content-Length framing")
            normalized = digits.lstrip("0") or "0"
            if canonical is not None and normalized != canonical:
                raise ValueError("HTTP response has conflicting Content-Length framing")
            canonical = normalized
    if canonical is None:
        return response.length
    length = 0
    for digit in canonical:
        length = length * 10 + ord(digit) - ord("0")
        if length > max_bytes:
            raise ValueError("HTTP binary payload exceeds byte limit")
    if response.length is None:
        # Identical comma lists have one entity boundary even if the native
        # parser treated their unnormalized field as close-delimited.
        response.length = length
    return response.length


def _read_binary(response: BinaryIO, *, max_bytes: int) -> bytes:
    """Check declared size and observe only the limit plus an overflow sentinel."""
    declared_size = None
    if isinstance(response, HTTPResponse):
        declared_size = _native_body_length(response, max_bytes=max_bytes)
        if declared_size == 0:
            return b""
        if declared_size is not None and declared_size > max_bytes:
            raise ValueError("HTTP binary payload exceeds byte limit")
    else:
        declared = getattr(response, "headers", {}).get("Content-Length")
        if declared is not None:
            digits = str(declared).strip()
            if digits.isascii() and digits.isdecimal():
                declared_size = 0
                for digit in digits:
                    declared_size = declared_size * 10 + ord(digit) - ord("0")
                    if declared_size > max_bytes:
                        raise ValueError("HTTP binary payload exceeds byte limit")
    payload = bytearray()
    while block := response.read(min(64 * 1024, max_bytes - len(payload) + 1)):
        if len(block) > max_bytes - len(payload):
            raise ValueError("HTTP binary payload exceeds byte limit")
        payload.extend(block)
    if declared_size is not None and len(payload) < declared_size:
        raise IncompleteRead(bytes(payload), declared_size - len(payload))
    return bytes(payload)


def fetch_url_bytes(
    request: Request,
    *,
    insecure: bool,
    timeout: float | None,
    max_bytes: int = TEXT_MAX_BYTES,
    max_attempts: int = HTTP_REQUEST_RETRIES,
) -> bytes:
    """Bound each response and use no more than the shared retry budget."""
    validate_http_url(request.full_url)
    if type(insecure) is not bool:
        raise ValueError("insecure must be a boolean")
    if type(max_bytes) is not int or max_bytes <= 0:
        raise ValueError("max_bytes must be a positive integer")
    if (
        type(max_attempts) is not int
        or max_attempts <= 0
        or max_attempts > HTTP_REQUEST_RETRIES
    ):
        raise ValueError("max_attempts must be within the shared transport budget")
    if timeout is None:
        timeout = TEXT_SOCKET_TIMEOUT
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise ValueError("timeout must be positive and finite")
    try:
        socket_timeout = float(timeout)
    except (ValueError, OverflowError) as error:
        raise ValueError("timeout must be positive and finite") from error
    if not math.isfinite(socket_timeout) or socket_timeout <= 0:
        raise ValueError("timeout must be positive and finite")
    context = build_ssl_context(insecure=insecure)
    last_error: TimeoutError | URLError | None = None
    for attempt in range(max_attempts):
        try:
            manager = urlopen(request, context=context, timeout=socket_timeout)  # nosec B310
            response = manager.__enter__()
            try:
                payload = _read_binary(response, max_bytes=max_bytes)
            except BaseException as primary:
                try:
                    manager.__exit__(type(primary), primary, primary.__traceback__)
                except BaseException as close_error:

                    def response_close_note(
                        error: BaseException = close_error,
                    ) -> str:
                        return f"HTTP response close failed: {error}"

                    add_cleanup_note(primary, response_close_note)
                raise
        except URLError as error:
            last_error = error
            if isinstance(error, HTTPError):
                try:
                    error.close()
                except Exception as close_error:

                    def http_error_close_note(error: Exception = close_error) -> str:
                        return f"HTTP error response close failed: {error}"

                    add_cleanup_note(error, http_error_close_note)
            if (
                not insecure
                and allow_insecure_tls_fallback()
                and should_retry_insecure_tls(error)
                and attempt + 1 < max_attempts
            ):
                context = build_ssl_context(insecure=True)
                insecure = True
                continue
            if (
                not should_retry_transient_network_error(error)
                or attempt + 1 >= max_attempts
            ):
                raise
        except TimeoutError as error:
            last_error = error
            if (
                not should_retry_transient_network_error(error)
                or attempt + 1 >= max_attempts
            ):
                raise
        else:
            manager.__exit__(None, None, None)
            return payload
        time.sleep(float(attempt + 1))
    if last_error is not None:
        raise last_error
    raise RuntimeError("HTTP request completed without returning bytes")
