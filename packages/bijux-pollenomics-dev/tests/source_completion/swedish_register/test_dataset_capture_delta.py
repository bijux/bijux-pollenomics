"""Compare native source occurrences without claiming complete archive coverage."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register import (
    dataset_capture_delta as delta,
)


def record() -> dict[str, Any]:
    return {
        "site": {
            "siteid": 1,
            "collectionunit": {
                "collectionunitid": 2,
                "dataset": {
                    "datasetid": 3,
                    "samples": [
                        {
                            "sampleid": 11,
                            "depth": 5,
                            "ages": [{"age": 500}],
                            "datum": [
                                {"taxonid": 1, "value": 2},
                                {"taxonid": 1, "value": 2},
                            ],
                        },
                        {"sampleid": 12, "depth": 10, "ages": [], "datum": []},
                    ],
                },
            },
        }
    }


def samples(value: dict[str, Any]) -> list[dict[str, Any]]:
    return cast(
        list[dict[str, Any]], value["site"]["collectionunit"]["dataset"]["samples"]
    )


def test_replacement_changes_membership_despite_equal_totals() -> None:
    before = record()
    after = deepcopy(before)
    samples(after)[1]["sampleid"] = 13
    result = delta.compare_dataset_records(before, after)
    assert result["before_samples"] == result["after_samples"] == 2
    assert result["added_sample_ids"] == [13]
    assert result["withdrawn_sample_ids"] == [12]


def test_age_datum_and_other_changes_are_distinct_and_retain_multiplicity() -> None:
    before = record()
    after = deepcopy(before)
    samples(after)[0]["ages"][0]["age"] = 501
    samples(after)[0]["datum"].pop()
    samples(after)[1]["depth"] = 11
    result = delta.compare_dataset_records(before, after)
    assert result["age_payload_changed_sample_ids"] == [11]
    assert result["datum_payload_changed_sample_ids"] == [11]
    assert result["other_sample_payload_changed_ids"] == [12]
    assert (result["before_datum_occurrences"], result["after_datum_occurrences"]) == (
        2,
        1,
    )


def test_owner_swap_duplicate_and_boolean_id_are_refused() -> None:
    before = record()
    changed = deepcopy(before)
    changed["site"]["collectionunit"]["collectionunitid"] = 9
    with pytest.raises(ValueError, match="owner differs"):
        delta.compare_dataset_records(before, changed)
    changed = deepcopy(before)
    samples(changed)[1]["sampleid"] = 11
    with pytest.raises(ValueError, match="Duplicate sample"):
        delta.compare_dataset_records(before, changed)
    changed = deepcopy(before)
    samples(changed)[1]["sampleid"] = True
    with pytest.raises(ValueError, match="Invalid sample ID"):
        delta.compare_dataset_records(before, changed)


def test_order_does_not_change_source_occurrence_comparison() -> None:
    before = record()
    samples(before)[0]["ages"].append({"age": 600})
    after = deepcopy(before)
    samples(after).reverse()
    samples(after)[1]["ages"].reverse()
    assert (
        delta.compare_dataset_records(before, after)["age_payload_changed_sample_ids"]
        == []
    )


def test_capture_receipt_binds_response_and_refuses_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = json.dumps({"status": "success", "data": [record()]}).encode()
    (tmp_path / "body.json").write_bytes(body)
    receipt = {
        "schema_version": "neotoma-single-dataset-http-capture.v1",
        "capture_identity": "capture",
        "records": [
            {
                "role": "dataset_download",
                "requested_url": "https://api.neotomadb.org/v2.0/data/downloads/3",
                "body_file": "body.json",
                "http_status": 200,
                "body_complete": True,
                "retained_body_bytes": len(body),
                "retained_body_sha256": hashlib.sha256(body).hexdigest(),
            }
        ],
    }
    raw = json.dumps(receipt).encode()
    (tmp_path / "capture-manifest.json").write_bytes(raw)
    monkeypatch.setattr(
        delta, "load_validated_neotoma_raw_archive", lambda _p: ([record()], "snapshot")
    )
    digest = hashlib.sha256(raw).hexdigest()
    assert (
        delta.compare_retained_capture(tmp_path, tmp_path, digest)["before_samples"]
        == 2
    )
    (tmp_path / "body.json").write_bytes(body + b" ")
    with pytest.raises(ValueError, match="differs from receipt"):
        delta.compare_retained_capture(tmp_path, tmp_path, digest)
    with pytest.raises(ValueError, match="receipt digest differs"):
        delta.compare_retained_capture(tmp_path, tmp_path, "0" * 64)


def test_rejects_capture_endpoint_disagreeing_with_dataset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = json.dumps({"status": "success", "data": [record()]}).encode()
    (tmp_path / "body.json").write_bytes(body)
    receipt = {
        "schema_version": "neotoma-single-dataset-http-capture.v1",
        "records": [
            {
                "role": "dataset_download",
                "requested_url": "https://api.neotomadb.org/v2.0/data/downloads/4",
                "body_file": "body.json",
                "http_status": 200,
                "body_complete": True,
                "retained_body_bytes": len(body),
                "retained_body_sha256": hashlib.sha256(body).hexdigest(),
            }
        ],
    }
    raw = json.dumps(receipt).encode()
    (tmp_path / "capture-manifest.json").write_bytes(raw)
    monkeypatch.setattr(
        delta, "load_validated_neotoma_raw_archive", lambda _p: ([record()], "snapshot")
    )
    with pytest.raises(ValueError, match="endpoint and dataset ID differ"):
        delta.compare_retained_capture(
            tmp_path, tmp_path, hashlib.sha256(raw).hexdigest()
        )


def test_rejects_raw_archive_change_during_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = json.dumps({"status": "success", "data": [record()]}).encode()
    (tmp_path / "body.json").write_bytes(body)
    receipt = {
        "schema_version": "neotoma-single-dataset-http-capture.v1",
        "records": [
            {
                "role": "dataset_download",
                "requested_url": "https://api.neotomadb.org/v2.0/data/downloads/3",
                "body_file": "body.json",
                "http_status": 200,
                "body_complete": True,
                "retained_body_bytes": len(body),
                "retained_body_sha256": hashlib.sha256(body).hexdigest(),
            }
        ],
    }
    raw = json.dumps(receipt).encode()
    (tmp_path / "capture-manifest.json").write_bytes(raw)
    snapshots = iter(["first", "second"])
    monkeypatch.setattr(
        delta,
        "load_validated_neotoma_raw_archive",
        lambda _p: ([record()], next(snapshots)),
    )
    with pytest.raises(ValueError, match="changed during comparison"):
        delta.compare_retained_capture(
            tmp_path, tmp_path, hashlib.sha256(raw).hexdigest()
        )
