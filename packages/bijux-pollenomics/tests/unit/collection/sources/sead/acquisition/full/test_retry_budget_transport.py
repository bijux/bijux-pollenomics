"""Actual SEAD and shared-transport retry composition, entirely offline."""

from email.message import Message
from io import BytesIO
import ssl
import time
from typing import Any
from urllib.error import HTTPError, URLError

import pytest

from bijux_pollenomics.collection.sources.sead.acquisition import client, transport
from bijux_pollenomics.collection.sources.sead.acquisition.full import (
    SeadAcquisitionError,
    acquire_sead_table,
)
from bijux_pollenomics.core import http


def _error(code: int, retry_after: str | None = None) -> HTTPError:
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return HTTPError("https://browser.sead.se", code, "provider refusal", headers, None)


def _chunk() -> object:
    return client.fetch_sead_chunk(
        "tbl_sites",
        fetch_json_fn=transport.fetch_json,
        params=[("select", "site_id")],
        start=0,
        request_retries=2,
        request_timeout_seconds=1,
    )


def _full(sleep_fn: Any) -> Any:
    return acquire_sead_table(
        "tbl_sites",
        fetch_json_fn=transport.fetch_json,
        select="site_id",
        order_by=("site_id",),
        country_scope=("SE", "DK", "NO", "FI"),
        spatial_scope={"bbox": [4, 54, 35, 72]},
        parent_run_id="test-run",
        build_id="test-build",
        request_retries=2,
        sleep_fn=sleep_fn,
    )


def test_source_retry_budget_counts_actual_requests_and_backpressure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delays: list[float] = []
    monkeypatch.setattr(time, "sleep", delays.append)
    monkeypatch.delenv(http.INSECURE_TLS_ENV_VAR, raising=False)
    cases: tuple[tuple[list[Exception], int, list[float], int | None], ...] = (
        ([_error(404)], 1, [], 404),
        ([_error(429, "120")], 1, [], 429),
        ([_error(503), _error(503)], 2, [1.0], 503),
        ([URLError("network"), URLError("network")], 2, [1.0], None),
        ([TimeoutError("timeout"), TimeoutError("timeout")], 2, [1.0], None),
    )

    def check_case(
        failures: list[Exception],
        expected_calls: int,
        expected_delays: list[float],
        expected_status: int | None,
    ) -> None:
        delays.clear()
        calls: list[object] = []

        def fail(*args: object, **kwargs: object) -> Any:
            calls.append((args, kwargs))
            raise failures[min(len(calls) - 1, len(failures) - 1)]

        monkeypatch.setattr(http, "urlopen", fail)
        with pytest.raises((HTTPError, URLError, TimeoutError)) as caught:
            _chunk()
        assert len(calls) == expected_calls
        assert delays == expected_delays
        if expected_status is not None:
            assert isinstance(caught.value, HTTPError)
            assert caught.value.code == expected_status

    for case in cases:
        check_case(*case)


def test_source_retry_after_and_success_are_not_hidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delays: list[float] = []
    monkeypatch.setattr(time, "sleep", delays.append)
    calls: list[object] = []

    def fetch(*args: object, **kwargs: object) -> Any:
        calls.append((args, kwargs))
        if len(calls) == 1:
            raise _error(429, "7")
        return BytesIO(b"[]")

    monkeypatch.setattr(http, "urlopen", fetch)
    assert _chunk() == []
    assert len(calls) == 2
    assert delays == [7.0]
    calls.clear()
    delays.clear()

    def success(*args: object, **kwargs: object) -> BytesIO:
        calls.append((args, kwargs))
        return BytesIO(b"[]")

    monkeypatch.setattr(http, "urlopen", success)
    assert _chunk() == []
    assert len(calls) == 1
    assert delays == []


def test_full_acquisition_receipt_counts_actual_attempts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []
    delays: list[float] = []

    def unavailable(*args: object, **kwargs: object) -> Any:
        calls.append((args, kwargs))
        raise _error(503, "7")

    monkeypatch.setattr(http, "urlopen", unavailable)
    with pytest.raises(SeadAcquisitionError) as raised:
        _full(delays.append)
    receipt = raised.value.result.receipt
    assert len(calls) == 2
    assert delays == [7.0]
    assert receipt["status"] == "failed"
    assert receipt["failure_reason"] == "terminal_request_failure"
    result_fields = receipt["result"]
    assert isinstance(result_fields, dict)
    assert result_fields["attempt_count"] == 2


def test_certificate_fallback_requires_opt_in_and_uses_outer_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delays: list[float] = []
    monkeypatch.setattr(time, "sleep", delays.append)
    contexts: list[ssl.SSLContext | None] = []

    def fetch(*args: object, **kwargs: Any) -> Any:
        contexts.append(kwargs["context"])
        if contexts[-1] is None:
            raise URLError(ssl.SSLCertVerificationError("certificate refused"))
        return BytesIO(b"[]")

    monkeypatch.setattr(http, "urlopen", fetch)
    monkeypatch.setenv(http.INSECURE_TLS_ENV_VAR, "1")
    assert _chunk() == []
    assert len(contexts) == 2 and contexts[0] is None
    assert contexts[1] is not None and contexts[1].verify_mode == ssl.CERT_NONE
    contexts.clear()
    delays.clear()
    monkeypatch.delenv(http.INSECURE_TLS_ENV_VAR)
    with pytest.raises(URLError):
        _chunk()
    assert contexts == [None, None]


def test_public_collection_retries_only_the_declared_actual_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.collection.sources.sead import collection

    calls: list[object] = []
    delays: list[float] = []

    def unavailable(*args: object, **kwargs: object) -> Any:
        calls.append((args, kwargs))
        raise _error(503, "7")

    monkeypatch.setattr(client, "SEAD_REQUEST_RETRIES", 2)
    monkeypatch.setattr(time, "sleep", delays.append)
    monkeypatch.setattr(http, "urlopen", unavailable)
    with pytest.raises(SeadAcquisitionError) as raised:
        collection.fetch_sead_rows("tbl_sites", select="site_id")
    assert len(calls) == 2
    assert delays == [7.0]
    result_fields = raised.value.result.receipt["result"]
    assert isinstance(result_fields, dict)
    assert result_fields["attempt_count"] == 2


def test_full_acquisition_explicit_tls_exception_is_budgeted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    contexts: list[ssl.SSLContext | None] = []
    delays: list[float] = []

    def fetch(*args: object, **kwargs: Any) -> Any:
        contexts.append(kwargs["context"])
        if contexts[-1] is None:
            raise URLError(ssl.SSLCertVerificationError("certificate refused"))
        return BytesIO(b"[]")

    monkeypatch.setenv(http.INSECURE_TLS_ENV_VAR, "1")
    monkeypatch.setattr(http, "urlopen", fetch)
    result = _full(delays.append)
    assert result.receipt["status"] == "complete"
    assert result.receipt["result"]["attempt_count"] == 2
    assert delays == [1.0]
    assert len(contexts) == 2 and contexts[0] is None
    assert contexts[1] is not None and contexts[1].verify_mode == ssl.CERT_NONE


def test_exact_range_eof_does_not_retry_http_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.collection.sources.sead import collection

    calls: list[object] = []
    headers = Message()
    headers["Content-Range"] = "*/0"

    def exhausted(*args: object, **kwargs: object) -> Any:
        calls.append((args, kwargs))
        raise HTTPError("https://browser.sead.se", 416, "range", headers, None)

    monkeypatch.setattr(http, "urlopen", exhausted)
    assert collection.fetch_sead_rows("tbl_sites", select="site_id") == []
    assert len(calls) == 1


def test_retry_after_cap_for_rate_limit_and_service_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delays: list[float] = []
    monkeypatch.setattr(time, "sleep", delays.append)

    def check(code: int, seconds: int, *, allowed: bool) -> None:
        calls: list[object] = []
        delays.clear()

        def fetch(*args: object, **kwargs: object) -> Any:
            calls.append((args, kwargs))
            if len(calls) == 1:
                raise _error(code, str(seconds))
            return BytesIO(b"[]")

        monkeypatch.setattr(http, "urlopen", fetch)
        if allowed:
            assert _chunk() == []
            assert len(calls) == 2
            assert delays == [float(seconds)]
        else:
            with pytest.raises(HTTPError) as caught:
                _chunk()
            assert caught.value.code == code
            assert len(calls) == 1
            assert delays == []

    for code in (429, 503):
        check(code, 60, allowed=True)
        check(code, 61, allowed=False)


@pytest.mark.parametrize("code", [429, 503])
@pytest.mark.parametrize(
    ("header", "delay"),
    [(" 0 ", 0.0), ("\t7  ", 7.0), (" 60\t", 60.0), (" 61 ", None), (" 120 ", None)],
)
def test_retry_after_whitespace_preserves_cap_and_retry_count(
    monkeypatch: pytest.MonkeyPatch, code: int, header: str, delay: float | None
) -> None:
    delays: list[float] = []
    calls: list[object] = []
    monkeypatch.setattr(time, "sleep", delays.append)

    def fetch(*args: object, **kwargs: object) -> Any:
        calls.append((args, kwargs))
        if len(calls) == 1:
            raise _error(code, header)
        return BytesIO(b"[]")

    monkeypatch.setattr(http, "urlopen", fetch)
    if delay is None:
        with pytest.raises(HTTPError) as caught:
            _chunk()
        assert caught.value.code == code
        assert len(calls) == 1 and delays == []
    else:
        assert _chunk() == []
        assert len(calls) == 2 and delays == [delay]


def test_retry_after_dates_and_malformed_values_preserve_existing_policy() -> None:
    assert (
        client.sead_retry_delay(_error(429, " Thu, 01 Jan 1970 00:00:00 GMT "), 2) == 0
    )
    assert (
        client.sead_retry_delay(_error(503, " Fri, 01 Jan 2100 00:00:00 GMT "), 2)
        is None
    )
    assert client.sead_retry_delay(_error(429, " invalid "), 2) == 2
    assert client.sead_retry_delay(_error(429), 2) == 2


def test_one_shot_transport_rejects_invalid_attempt_budgets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from urllib.request import Request

    calls: list[object] = []
    monkeypatch.setattr(http, "urlopen", lambda *args, **kwargs: calls.append(args))
    for invalid in (0, -1, True, 1.0, http.HTTP_REQUEST_RETRIES + 1):
        with pytest.raises(ValueError, match="max_attempts"):
            http.fetch_url_bytes(
                Request("https://example.test"),
                insecure=False,
                timeout=1,
                max_attempts=invalid,  # type: ignore[arg-type]
            )
    assert calls == []


def test_injected_callback_without_insecure_keyword_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []
    delays: list[float] = []
    monkeypatch.setenv(http.INSECURE_TLS_ENV_VAR, "1")
    monkeypatch.setattr(time, "sleep", delays.append)

    def incapable(
        url: str,
        *,
        params: object,
        headers: object,
        timeout: float,
    ) -> object:
        calls.append((url, params, headers, timeout))
        raise URLError(ssl.SSLCertVerificationError("certificate refused"))

    with pytest.raises(URLError) as caught:
        client.fetch_sead_chunk(
            "tbl_sites",
            fetch_json_fn=incapable,
            params=[("select", "site_id")],
            start=0,
            request_retries=2,
            request_timeout_seconds=1,
        )
    assert len(calls) == 1
    assert delays == []
    assert any(
        "callback does not support insecure" in note for note in caught.value.__notes__
    )
    calls.clear()
    delays.clear()
    with pytest.raises(SeadAcquisitionError) as raised:
        acquire_sead_table(
            "tbl_sites",
            fetch_json_fn=incapable,
            select="site_id",
            order_by=("site_id",),
            country_scope=("SE", "DK", "NO", "FI"),
            spatial_scope={"bbox": [4, 54, 35, 72]},
            parent_run_id="test-run",
            build_id="test-build",
            request_retries=2,
            sleep_fn=delays.append,
        )
    assert len(calls) == 1
    assert delays == []
    receipt = raised.value.result.receipt
    assert receipt["status"] == "failed"
    assert receipt["failure_reason"] == "terminal_request_failure"
    pagination = receipt["pagination"]
    assert isinstance(pagination, dict)
    assert pagination["complete"] is False
    result_fields = receipt["result"]
    assert isinstance(result_fields, dict)
    assert result_fields["attempt_count"] == 1
    failures = receipt["failures"]
    assert isinstance(failures, list)
    assert len(failures) == 1
    assert failures[0]["retryable"] is False
    assert "callback does not support insecure" in failures[0]["message"]


def test_context_transport_certificate_refusal_preserves_actual_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.collection.sources.sead.acquisition.context import (
        SeadContextSite,
        workflow,
    )

    monkeypatch.setenv(http.INSECURE_TLS_ENV_VAR, "1")
    calls: list[object] = []

    def opener(*args: object, **kwargs: object) -> Any:
        calls.append((args, kwargs))
        raise URLError(ssl.SSLCertVerificationError("certificate refused"))

    # The actual context path uses one request; the second run challenges a
    # widened outer budget without changing the context transport's policy.
    real_acquire = acquire_sead_table

    def check(retries: int) -> None:
        calls.clear()

        def acquire(table: str, **kwargs: Any) -> Any:
            kwargs["request_retries"] = retries
            return real_acquire(table, **kwargs)

        monkeypatch.setattr(workflow, "acquire_sead_table", acquire)
        collector = workflow.ContextCollector(
            sites=(
                SeadContextSite(2, "c3e38c42-36ad-40dd-8958-436ad141d108", "review"),
            ),
            run_id="context-test",
            parent_run_id="parent-test",
            build_id="build-test",
            opener=opener,
        )
        with pytest.raises(SeadAcquisitionError):
            collector.acquire()
        assert len(calls) == 1
        assert collector.transport.request_count == 1
        assert len(collector.query_receipts) == 1
        receipt = collector.query_receipts[0]
        assert receipt["status"] == "failed"
        pagination = receipt["pagination"]
        assert isinstance(pagination, dict)
        assert pagination["complete"] is False
        result = receipt["result"]
        assert isinstance(result, dict)
        assert result["attempt_count"] == 1
        failures = receipt["failures"]
        assert isinstance(failures, list)
        if retries == 2:
            assert failures[0]["retryable"] is False
            assert "callback does not support insecure" in failures[0]["message"]

    for retries in (1, 2):
        check(retries)


@pytest.mark.parametrize("outcome", ["complete", "recover", "exhaust"])
def test_incomplete_page_preserves_completed_pages_and_request_budget(
    monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    """Only complete response bodies contribute rows or prove exhaustion."""
    import json

    class Response(BytesIO):
        def __init__(self, body: bytes, length: int | None = None) -> None:
            super().__init__(body)
            self.headers = Message()
            self.headers["Content-Length"] = str(
                len(body) if length is None else length
            )

    secret = b'[{"site_id":99,"private":"not-a-complete-page"}'
    first = b'[{"site_id":1}]'
    second = b'[{"site_id":2}]'
    pages: list[tuple[bytes, int | None]] = [(first, None)]
    if outcome in {"recover", "exhaust"}:
        pages.append((secret, len(secret) + 7))
    if outcome == "exhaust":
        pages.append((secret, len(secret) + 7))
    else:
        pages.extend([(second, None), (b"[]", None)])
    ranges: list[str | None] = []
    delays: list[float] = []

    def opener(request: Any, **kwargs: Any) -> Response:
        ranges.append(request.get_header("Range"))
        body, length = pages.pop(0)
        return Response(body, length)

    monkeypatch.setattr(http, "urlopen", opener)
    kwargs: dict[str, Any] = {
        "fetch_json_fn": transport.fetch_json,
        "select": "site_id",
        "order_by": ("site_id",),
        "country_scope": ("SE", "DK", "NO", "FI"),
        "spatial_scope": {"bbox": [4, 54, 35, 72]},
        "parent_run_id": "test-run",
        "build_id": "test-build",
        "request_retries": 2,
        "sleep_fn": delays.append,
    }
    if outcome == "exhaust":
        with pytest.raises(SeadAcquisitionError) as raised:
            acquire_sead_table("tbl_sites", **kwargs)
        result = raised.value.result
        assert result.rows == ({"site_id": 1},)
        assert result.receipt["status"] == "partial"
        assert result.receipt["failure_reason"] == "terminal_request_failure"
        pagination = result.receipt["pagination"]
        assert isinstance(pagination, dict)
        assert pagination["pages"] == [{"page": 1, "range": "0-999", "row_count": 1}]
        assert pagination["complete"] is False
        failures = result.receipt["failures"]
        assert isinstance(failures, list)
        assert [item["error_type"] for item in failures] == [
            "IncompleteRead",
            "IncompleteRead",
        ]
        assert all(item["range"] == "1-1000" for item in failures)
        assert "not-a-complete-page" not in json.dumps(result.receipt)
        assert ranges == ["0-999", "1-1000", "1-1000"]
    else:
        result = acquire_sead_table("tbl_sites", **kwargs)
        assert result.rows == ({"site_id": 1}, {"site_id": 2})
        assert result.receipt["status"] == "complete"
        pagination = result.receipt["pagination"]
        assert isinstance(pagination, dict)
        assert pagination["complete"] is True
        assert pagination["pages"][-1]["eof"] == {"kind": "empty_json_array"}
        assert ranges == (
            ["0-999", "1-1000", "1-1000", "2-1001"]
            if outcome == "recover"
            else ["0-999", "1-1000", "2-1001"]
        )
    receipt_result = result.receipt["result"]
    assert isinstance(receipt_result, dict)
    assert receipt_result["attempt_count"] == len(ranges)
    assert delays == ([1.0] if outcome != "complete" else [])
    assert not pages


def test_chunk_incomplete_body_uses_outer_retry_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[int] = []
    delays: list[float] = []

    class Truncated(BytesIO):
        def __init__(self) -> None:
            super().__init__(b"[")
            self.headers = Message()
            self.headers["Content-Length"] = "10"

    def opener(*args: object, **kwargs: object) -> Truncated:
        calls.append(1)
        return Truncated()

    monkeypatch.setattr(http, "urlopen", opener)
    monkeypatch.setattr(time, "sleep", delays.append)
    from http.client import IncompleteRead

    with pytest.raises(IncompleteRead):
        _chunk()
    assert len(calls) == 2
    assert delays == [1.0]
