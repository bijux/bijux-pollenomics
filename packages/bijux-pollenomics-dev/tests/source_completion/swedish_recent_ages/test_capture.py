"""Capture refuses missing authority and source/screen owner mutations."""

from copy import deepcopy
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    build_age_claim,
)
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.source_completion.swedish_recent_ages import capture
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.authorized_claims import (
    reconcile_authorized_claims,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.products import (
    recent_extension_csv,
)


@pytest.mark.parametrize("point_kind", ["signed", "null", "omitted"])
def test_capture_requires_all_scoped_sources_before_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, point_kind: str
) -> None:
    age: dict[str, Any] = {"age": -7.4, "agetype": "Calibrated radiocarbon years BP"}
    if point_kind != "signed":
        age.update(age=None, ageyounger=-20, ageolder=40)
        if point_kind == "omitted":
            age.pop("age")
    owner = {
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "dataset_id": "neotoma:dataset:3",
        "country_code": "SE",
    }
    sample = {"sample_id": "neotoma:sample:4", **owner}
    decision = {
        **sample,
        "screen_status": "refused",
        "lra_admission_status": "refused",
        "reason_codes": ["no_sample_owned_comparable_typed_age"],
        "count_candidate_observations": 0,
    }
    claim = build_age_claim(
        age,
        occurrence=1,
        sample_id=sample["sample_id"],
        dataset_id=owner["dataset_id"],
        collection_unit_id=owner["collection_unit_id"],
        site_id=owner["site_id"],
        country_code="SE",
        default_source_id=None,
        chronology_ids_by_source={},
        source_snapshot_id="source",
        build_id="build",
        orphans=[],
    )
    unit = {
        "collection_unit_id": owner["collection_unit_id"],
        "site_id": owner["site_id"],
        "source_payload": {"colldate": "1997-02-01"},
    }
    manifest_bytes = b"normalized"
    screen = {
        "source_snapshot_id": "source",
        "normalized_build_id": "build",
        "raw_manifest_sha256": "raw",
        "normalized_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "sample_decisions": [decision],
    }
    screen_bytes = json.dumps(screen).encode()
    path = tmp_path / "screen.json"
    path.write_bytes(screen_bytes)
    surfaces: dict[str, list[dict[str, Any]]] = {
        "samples": [sample],
        "age_claims": [claim],
        "collection_units": [unit],
        "chronologies": [],
    }

    class Evidence:
        raw_files = (("manifest.json", "raw"),)
        owner_evidence_status = "legacy_unverified"

        def __init__(self) -> None:
            self.manifest_bytes = manifest_bytes

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "source", "build_id": "build"}

        def rows(self, surface: str) -> list[Any]:
            return [
                SimpleNamespace(payload=lambda value=value: deepcopy(value))
                for value in surfaces[surface]
            ]

        def assert_unchanged(self) -> None:
            pass

    fields = {
        "site_id": 1,
        "collection_unit_id": 2,
        "dataset_id": 3,
        "sample_ages": {"4": {"present": True, "value": [age]}},
        "collection_date": {"present": True, "value": "1997-02-01"},
    }
    result = SimpleNamespace(
        value=fields,
        plan=SimpleNamespace(sources=(), purpose="swedish-chronology-review"),
        authorities=(),
    )
    monkeypatch.setattr(capture, "read_neotoma_evidence", lambda *_args: Evidence())
    monkeypatch.setattr(
        capture, "materialize_selected_chronology", lambda *_a, **_k: ({3: result}, {})
    )
    args: dict[str, Any] = {
        "policy_bytes": b"policy",
        "capture_receipt_bytes": b"receipt",
        "trusted_capture_sha256": "capture",
        "public_responses": {},
        "historical_records": tmp_path,
    }
    account = capture.capture_signed_frame(
        tmp_path, tmp_path, path, sha256(screen_bytes).hexdigest(), **args
    )
    expected_route = (
        "negative_source_point"
        if point_kind == "signed"
        else "unresolved_source_interval"
    )
    assert account["review"]["sample_routes"] == {f"refused:{expected_route}": 1}
    record = account["review"]["samples"][0]["claims"][0]
    if point_kind != "signed":
        assert record["point_bp"] is None
        assert record["point_window"]["point_window"] == "unresolved"
        assert (
            record["collection_year_relation"]["relation"] == "source_point_unavailable"
        )
        assert (
            record["collection_year_relation"]["source_calendar_year_approximate"]
            is None
        )
    if point_kind != "signed":
        rendered = list(
            csv.DictReader(StringIO(recent_extension_csv(account["review"]).decode()))
        )
        assert len(rendered) == 1
        assert rendered[0]["point_bp"] == ""
        assert rendered[0]["chronology_id"] == ""
        assert rendered[0]["scientific_admission"] == "not_admitted"
        assert (rendered[0]["younger_bp"], rendered[0]["older_bp"]) == ("-20", "40")
        assert rendered[0]["route"] == "unresolved_source_interval"
        assert rendered[0]["point_window"] == "unresolved"
        assert rendered[0]["collection_year_relation"] == "source_point_unavailable"
        for change in (
            "classification",
            "bounds",
            "point_window",
            "calendar_year",
            "model_key",
        ):
            tampered = deepcopy(account["review"])
            changed = tampered["samples"][0]["claims"][0]
            if change == "classification":
                changed["classification"] = "negative_source_point"
            elif change == "bounds":
                changed["younger_bp"] = 0
            elif change == "point_window":
                changed["point_window"]["point_window"] = "0_to_100_bp"
            elif change == "calendar_year":
                changed["collection_year_relation"][
                    "source_calendar_year_approximate"
                ] = "1950"
            else:
                changed.pop("chronology_id")
            with pytest.raises(ValueError, match="source point"):
                recent_extension_csv(tampered)
    assert "native_age_presence" not in account
    with_presence = capture.capture_signed_frame(
        tmp_path,
        tmp_path,
        path,
        sha256(screen_bytes).hexdigest(),
        include_native_age_presence=True,
        **args,
    )
    assert {
        key: value
        for key, value in with_presence.items()
        if key != "native_age_presence"
    } == account
    assert with_presence["native_age_presence"]["neotoma:sample:4"] == {
        "dataset_id": "neotoma:dataset:3",
        "collection_unit_id": "neotoma:collection-unit:2",
        "site_id": "neotoma:site:1",
        "ages_present": True,
        "ages_null": False,
        "native_age_occurrences": 1,
        "normalized_age_occurrences": 1,
        "typed_or_numeric_age_occurrences": 1,
        "null_valued_age_occurrences": 0,
        "native_correspondence_verified": True,
    }
    protocol = tmp_path / "protocol.json"
    protocol.write_bytes(b"{}")
    with pytest.raises(ValueError, match="protocol differs"):
        capture.capture_signed_frame(
            tmp_path,
            tmp_path,
            path,
            sha256(screen_bytes).hexdigest(),
            transfer_protocol_path=protocol,
            transfer_protocol_sha256="a" * 64,
            **args,
        )
    monkeypatch.setattr(
        capture,
        "materialize_selected_chronology",
        lambda *_a, **_k: ({}, {3: "review_decision_or_condition_refused"}),
    )
    with pytest.raises(SourceUseRefusal):
        capture.capture_signed_frame(
            tmp_path, tmp_path, path, sha256(screen_bytes).hexdigest(), **args
        )
    monkeypatch.setattr(
        capture, "materialize_selected_chronology", lambda *_a, **_k: ({3: result}, {})
    )
    surfaces["age_claims"][0]["chronology_id"] = "neotoma:chronology:2:999"
    with pytest.raises(ValueError, match="chronology owner"):
        capture.capture_signed_frame(
            tmp_path, tmp_path, path, sha256(screen_bytes).hexdigest(), **args
        )
    surfaces["age_claims"][0]["chronology_id"] = None
    surfaces["collection_units"][0]["site_id"] = "neotoma:site:99"
    with pytest.raises(ValueError, match="collection date owner"):
        capture.capture_signed_frame(
            tmp_path, tmp_path, path, sha256(screen_bytes).hexdigest(), **args
        )


def test_native_presence_distinguishes_absent_null_empty_and_null_valued_record() -> (
    None
):
    selected = {
        "dataset_id": 3,
        "collection_unit_id": 2,
        "site_id": 1,
        "sample_ages": {
            "4": {"present": False, "value": None},
            "5": {"present": True, "value": None},
            "6": {"present": True, "value": []},
            "7": {"present": True, "value": [{"age": None, "agetype": None}]},
        },
    }
    null_claim = build_age_claim(
        {"age": None, "agetype": None},
        occurrence=1,
        sample_id="neotoma:sample:7",
        dataset_id="neotoma:dataset:3",
        collection_unit_id="neotoma:collection-unit:2",
        site_id="neotoma:site:1",
        country_code="SE",
        default_source_id=None,
        chronology_ids_by_source={},
        source_snapshot_id="source",
        build_id="build",
        orphans=[],
    )
    bound = reconcile_authorized_claims(selected, [null_claim])
    rows = capture._age_presence(selected, bound)
    for suffix, present, null, count in (
        ("4", False, False, 0),
        ("5", True, True, 0),
        ("6", True, False, 0),
        ("7", True, False, 1),
    ):
        row = rows[f"neotoma:sample:{suffix}"]
        assert (
            row["ages_present"],
            row["ages_null"],
            row["native_age_occurrences"],
            row["normalized_age_occurrences"],
        ) == (present, null, count, count)
        assert row["typed_or_numeric_age_occurrences"] == 0
        assert row["null_valued_age_occurrences"] == (1 if suffix == "7" else 0)
        assert row["native_correspondence_verified"] is True
    with pytest.raises(ValueError, match="occurrence counts"):
        reconcile_authorized_claims(selected, [])
