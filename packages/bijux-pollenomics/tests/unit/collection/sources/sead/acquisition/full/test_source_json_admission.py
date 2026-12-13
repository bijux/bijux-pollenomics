"""Native bytes must be unambiguous before SEAD identity admission."""

import pytest

from bijux_pollenomics.collection.sources.sead import collection as production
from bijux_pollenomics.collection.sources.sead.acquisition.full import (
    SeadAcquisitionError,
)
from bijux_pollenomics.core import http


def test_initial_source_bytes_refuse_ambiguous_or_nonfinite_json(monkeypatch):
    for body in (
        b'[{"site_id":1,"site_id":1}]',
        b'[{"site_id":1,"site_id":2}]',
        b'[{"site_id":1,"site\\u005fid":2}]',
        b'[{"site_id":1,"metadata":{"x":1,"x":2}}]',
        b'[{"site_id":1,"value":NaN}]',
        b'[{"site_id":1,"value":Infinity}]',
        b'[{"site_id":1,"value":-Infinity}]',
        b'[{"site_id":1,"value":1e9999}]',
        b'[{"site_id":1',
        b'[{"site_id":1,"name":"\xff"}]',
    ):
        calls = []

        def transfer(request, _calls=calls, _body=body, **_kwargs):
            _calls.append(request.full_url)
            return _body

        monkeypatch.setattr(http, "fetch_url_bytes", transfer)
        with pytest.raises(SeadAcquisitionError) as raised:
            production.fetch_sead_rows("tbl_sites", select="site_id")
        receipt = raised.value.result.receipt
        assert receipt["status"] == "failed"
        assert receipt["failure_reason"] == "invalid_page_payload"
        assert receipt["pagination"]["complete"] is False
        assert receipt["failures"][0]["range"] == "0-999"
        assert receipt["failures"][0]["retryable"] is False
        assert len(calls) == 1


def test_linked_source_bytes_refuse_ambiguous_owner_before_join(monkeypatch):
    for body in (
        b'[{"sample_group_id":10,"site_id":1,"site_id":1}]',
        b'[{"sample_group_id":10,"site_id":1,"site_id":2}]',
        b'[{"sample_group_id":10,"site_id":1,"note":{"x":1,"x":2}}]',
        b'[{"sample_group_id":10,"site_id":1,"value":NaN}]',
        b'[{"sample_group_id":10,"site_id":1,"value":1e9999}]',
        b'[{"sample_group_id":10,"site_id":1,"name":"\xff"}]',
    ):
        calls = []

        def transfer(request, _calls=calls, _body=body, **_kwargs):
            _calls.append(request.full_url)
            assert "/tbl_sample_groups?" in request.full_url
            return _body

        monkeypatch.setattr(http, "fetch_url_bytes", transfer)
        rows = [{"site_id": 1}]
        with pytest.raises(ValueError, match="SEAD.*JSON") as raised:
            production.populate_sead_site_inventory_fields(rows)
        assert "/tbl_sample_groups" in str(raised.value)
        assert "range 0-999" in str(raised.value)
        assert rows == [{"site_id": 1}]
        assert len(calls) == 1


def test_valid_source_bytes_preserve_rows_and_page_completion(monkeypatch):
    calls = []

    def transfer(request, **_kwargs):
        calls.append(request.get_header("Range"))
        if len(calls) == 1:
            return b'[{"site_id":1,"name":"NaN","value":1.25}]'
        return b"[]"

    monkeypatch.setattr(http, "fetch_url_bytes", transfer)
    assert production.fetch_sead_rows("tbl_sites", select="site_id,name,value") == [
        {"site_id": 1, "name": "NaN", "value": 1.25}
    ]
    assert calls == ["0-999", "1-1000"]


def test_later_ambiguous_page_retains_partial_failure_and_request_context(monkeypatch):
    calls = []

    def transfer(request, **_kwargs):
        calls.append((request.full_url, request.get_header("Range")))
        if len(calls) == 1:
            return b'[{"site_id":1}]'
        return b'[{"site_id":2,"site_id":3}]'

    monkeypatch.setattr(http, "fetch_url_bytes", transfer)
    with pytest.raises(SeadAcquisitionError) as raised:
        production.fetch_sead_rows("tbl_sites", select="site_id")
    receipt = raised.value.result.receipt
    assert receipt["status"] == "partial"
    assert receipt["row_count"] == 1
    assert receipt["pagination"]["complete"] is False
    assert receipt["failure_reason"] == "invalid_page_payload"
    assert receipt["failures"][0]["range"] == "1-1000"
    assert receipt["failures"][0]["retryable"] is False
    assert "/tbl_sites" in receipt["failures"][0]["message"]
    assert [item[1] for item in calls] == ["0-999", "1-1000"]


def test_valid_linked_source_page_reaches_inventory_without_new_identity(monkeypatch):
    calls = []

    def transfer(request, **_kwargs):
        calls.append((request.full_url, request.get_header("Range")))
        if (
            "/tbl_sample_groups?" in request.full_url
            and request.get_header("Range") == "0-999"
        ):
            return b'[{"sample_group_id":10,"site_id":1}]'
        return b"[]"

    monkeypatch.setattr(http, "fetch_url_bytes", transfer)
    rows = [{"site_id": 1}]
    summary = production.populate_sead_site_inventory_fields(rows)
    assert rows[0]["sample_group_count"] == 1
    assert summary["sample_group_row_count"] == 1
    assert any("/tbl_sample_groups?" in url for url, _ in calls)


def test_injected_decoded_nonfinite_source_cannot_complete_a_receipt(monkeypatch):
    calls = []

    def fetch(url, **_kwargs):
        calls.append(url)
        return [{"site_id": 1, "nested": [{"value": float("nan")}]}]

    monkeypatch.setattr(production, "fetch_json", fetch)
    with pytest.raises(SeadAcquisitionError) as raised:
        production.fetch_sead_rows("tbl_sites", select="site_id,nested")
    receipt = raised.value.result.receipt
    assert receipt["status"] == "failed"
    assert receipt["failure_reason"] == "invalid_page_payload"
    assert receipt["pagination"]["complete"] is False
    assert receipt["failures"][0]["retryable"] is False
    assert len(calls) == 1


def test_injected_decoded_nonfinite_linked_value_cannot_join(monkeypatch):
    def fetch(_url, **_kwargs):
        return [{"sample_group_id": 10, "site_id": 1, "value": [float("inf")]}]

    monkeypatch.setattr(production, "fetch_json", fetch)
    rows = [{"site_id": 1}]
    with pytest.raises(ValueError, match="SEAD.*JSON.*range 0-999"):
        production.populate_sead_site_inventory_fields(rows)
    assert rows == [{"site_id": 1}]
