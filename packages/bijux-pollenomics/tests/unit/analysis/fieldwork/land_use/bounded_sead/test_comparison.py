"""The bounded comparison preserves source identities and endpoint ambiguity."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.fieldwork.land_use.bounded_sead.comparison import (
    classify_groups,
    partition_window,
)


def _claim(identifier: str, *, held: bool = False) -> dict[str, Any]:
    return {
        "chronology_claim_id": f"sead:site:dating_range:{identifier}",
        "source_family": "sead",
        "source_table": "tbl_analysis_dating_ranges",
        "source_record_id": identifier,
        "source_native_record_id": identifier,
        "site_uuid": "site",
        "source_site_id": "1",
        "country_code": "SE",
        "latitude_dd": 55.0,
        "longitude_dd": 13.0,
        "subject_type": "analysis_entity",
        "subject_id": identifier,
        "sample_group_id": 1,
        "physical_sample_id": 2,
        "analysis_entity_id": 3,
        "analysis_value_id": 4,
        "dataset_id": 5,
        "claim_type": "dating_range",
        "source_age_type": "AD",
        "source_age_unit": "calendar_year",
        "calibration_status": "not_applicable",
        "source_relation_path": [],
        "source_age_value": {
            "age_type": "AD",
            "low_value": 1600,
            "high_value": None,
            "low_qualifier": "före",
            "time_start_bp": None if held else 350,
            "time_end_bp": None if held else 350,
        },
        "younger_bp": None if held else 350,
        "older_bp": None if held else 350,
        "comparability_status": "context_only" if held else "comparable",
        "chronology_eligibility": "refused" if held else "eligible",
        "reason_codes": ["qualified_one_sided_interval"] if held else [],
    }


def _feature(ids: list[str]) -> dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [13.0, 55.0]},
        "properties": {
            "record_id": "1:dating_range:10",
            "source_url": "https://browser.sead.se/site/1",
            "site_uuid": "site",
            "record_count": len(ids),
            "time_start_bp": 350,
            "time_end_bp": 350,
            "temporal_semantics": {
                "chronology_claim_ids": [
                    f"sead:site:dating_range:{identifier}" for identifier in ids
                ],
                "source_record_ids": [int(identifier) for identifier in ids],
                "source_record_count": len(ids),
                "source_family": "sead",
                "evidence_class": "sead_dating_range",
                "original_labels": ["AD"],
                "uncertainty_notes": ["före"],
            },
        },
    }


def test_qualified_group_is_held_not_a_precise_point() -> None:
    groups = classify_groups(
        [_feature(["10"])], [_claim("10")], [_claim("10", held=True)]
    )
    assert len(groups["held"]) == 1
    assert not groups["eligible"]


def test_boundaries_are_ambiguous_but_interior_points_are_distinct() -> None:
    assert partition_window(100, 350, 350, 350) == "boundary_only"
    assert partition_window(350, 700, 350, 350) == "boundary_only"
    assert partition_window(100, 350, 225, 225) == "interior"
    assert partition_window(100, 350, 350, 400) == "boundary_only"
    assert partition_window(100, 350, 400, 500) == "disjoint"


def test_missing_duplicate_mixed_or_raw_drift_refuses() -> None:
    a, b = _claim("10"), _claim("11")
    with pytest.raises(ValueError):
        classify_groups([_feature(["10"])], [a], [])
    with pytest.raises(ValueError):
        classify_groups([_feature(["10", "10"])], [a], [a])
    with pytest.raises(ValueError):
        classify_groups([_feature(["10", "11"])], [a, b], [a, _claim("11", held=True)])
    drift = deepcopy(a)
    drift["source_age_value"]["low_value"] = 1599
    with pytest.raises(ValueError):
        classify_groups([_feature(["10"])], [a], [drift])
    unknown = deepcopy(a)
    unknown["comparability_status"] = "not_evaluated"
    with pytest.raises(ValueError, match="bounded status"):
        classify_groups([_feature(["10"])], [a], [unknown])


def test_feature_identity_and_derived_bounds_drift_refuse() -> None:
    original = _claim("10")
    wrong_site = _feature(["10"])
    wrong_site["properties"]["record_id"] = "2:dating_range:10"
    wrong_coords = _feature(["10"])
    wrong_coords["geometry"]["coordinates"][0] = 14.0
    wrong_native = _feature(["10"])
    wrong_native["properties"]["temporal_semantics"]["source_record_ids"] = ["11"]
    wrong_url = _feature(["10"])
    wrong_url["properties"]["source_url"] = "https://browser.sead.se/site/2"
    for feature in (wrong_site, wrong_coords, wrong_native, wrong_url):
        with pytest.raises(ValueError):
            classify_groups([feature], [original], [original])
    wrong_bounds = deepcopy(original)
    wrong_bounds["source_age_value"]["time_start_bp"] = 349
    with pytest.raises(ValueError, match="derived age bounds"):
        classify_groups([_feature(["10"])], [original], [wrong_bounds])


def test_mixed_kind_or_grouping_metadata_refuses() -> None:
    a, b = _claim("10"), _claim("11")
    b["claim_type"] = "dendrochronology"
    b["chronology_claim_id"] = "sead:site:dendrochronology:11"
    mixed = _feature(["10", "11"])
    mixed["properties"]["temporal_semantics"]["chronology_claim_ids"][1] = b[
        "chronology_claim_id"
    ]
    with pytest.raises(ValueError, match="group kind"):
        classify_groups([mixed], [a, b], [a, b])
    wrong_notes = _feature(["10"])
    wrong_notes["properties"]["temporal_semantics"]["uncertainty_notes"] = []
    with pytest.raises(ValueError, match="grouping metadata"):
        classify_groups([wrong_notes], [a], [a])


def test_summary_keeps_held_anchor_and_boundary_separate() -> None:
    from bijux_pollenomics.analysis.fieldwork.land_use.bounded_sead.comparison import (
        summarize_rows,
    )

    inside = _feature(["10"])
    inside["properties"].update(
        record_id="1:dating_range:10", time_start_bp=225, time_end_bp=225
    )
    boundary = _feature(["11"])
    boundary["properties"]["record_id"] = "1:dating_range:11"
    held = _feature(["12"])
    held["properties"]["record_id"] = "1:dating_range:12"
    row = {
        "target_name": "example",
        "latitude": "55",
        "longitude": "13",
        "time_start_bp": "100",
        "time_end_bp": "350",
        "time_label": "100-350 BP",
        "sead_temporal_record_count_20km": "3",
        "sead_site_count_20km": "1",
    }
    result = summarize_rows([row], {"eligible": [inside, boundary], "held": [held]})[0]
    assert result["legacy_overlap_features"] == 3
    assert result["eligible_interior_features"] == 1
    assert result["eligible_boundary_only_features"] == 1
    assert result["held_legacy_anchor_features"] == 1
    assert result["held_legacy_anchor_boundary_features"] == 1
    assert result["held_spatial_features"] == 1
    wrong = dict(row, sead_temporal_record_count_20km="4")
    with pytest.raises(ValueError, match="legacy"):
        summarize_rows([wrong], {"eligible": [inside, boundary], "held": [held]})


def test_source_bytes_refuse_drift(tmp_path: Path) -> None:
    import hashlib

    from bijux_pollenomics.analysis.fieldwork.land_use.bounded_sead.service import (
        read_pinned,
    )

    path = tmp_path / "source.json"
    path.write_bytes(b"original")
    assert read_pinned(path, hashlib.sha256(b"original").hexdigest()) == b"original"
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="identity"):
        read_pinned(path, hashlib.sha256(b"original").hexdigest())


def test_cli_prints_json_without_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import json
    import sys

    from bijux_pollenomics.analysis.fieldwork.land_use.bounded_sead import (
        __main__ as command,
    )

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "bounded-sead",
            "--repository",
            "/source",
            "--historical-boundary-root",
            "/authority",
            "--retained-bounded-product",
            "/retained-product.json",
        ],
    )

    def build_fixture(
        repository: Path,
        *,
        historical_boundary_root: Path,
        retained_bounded_product: Path,
    ) -> dict[str, str]:
        assert repository == Path("/source")
        assert historical_boundary_root == Path("/authority")
        assert retained_bounded_product == Path("/retained-product.json")
        return {"schema_version": "fixture"}

    monkeypatch.setattr(command, "build_sensitivity", build_fixture)
    command.main()
    assert json.loads(capsys.readouterr().out) == {"schema_version": "fixture"}
    assert list(tmp_path.iterdir()) == []


def test_retained_acquisition_reconciles_fieldwork_when_available() -> None:
    import os

    from bijux_pollenomics.analysis.fieldwork.land_use.bounded_sead.service import (
        build_sensitivity,
    )

    root = os.environ.get("BIJUX_SEAD_REFERENCE_ROOT")
    authority = os.environ.get("BIJUX_SEAD_HISTORICAL_BOUNDARIES")
    if not root or not authority:
        pytest.skip(
            "retained acquisition and historical boundary authority not configured"
        )
    retained = os.environ.get("BIJUX_SEAD_RETAINED_BOUNDED_PRODUCT")
    result = build_sensitivity(
        Path(root),
        historical_boundary_root=Path(authority),
        retained_bounded_product=Path(retained) if retained else None,
    )
    assert result["bounded_product_origin"] == (
        "retained_pinned_product" if retained else "source_replay"
    )
    assert result["feature_population"] == {
        "legacy_features": 7244,
        "bounded_eligible_groups": 6255,
        "bounded_held_groups": 989,
    }
    assert result["target_window_count"] == 150
    assert sum(row["held_legacy_anchor_features"] for row in result["rows"]) == 244
    assert (
        sum(row["held_legacy_anchor_boundary_features"] for row in result["rows"]) == 6
    )
    assert sum(row["eligible_boundary_only_features"] for row in result["rows"]) == 0
    target = next(
        row
        for row in result["rows"]
        if row["target_name"] == "Gullåkra" and row["time_label"] == "100-350 BP"
    )
    assert (
        target["legacy_overlap_features"],
        target["eligible_interior_features"],
        target["held_legacy_anchor_features"],
        target["held_spatial_features"],
    ) == (120, 108, 12, 53)


def test_source_drift_after_snapshot_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import json

    from bijux_pollenomics.analysis.fieldwork.land_use.bounded_sead import service

    epoch = dict.fromkeys(
        (
            "source_run_id",
            "source_scope_id",
            "source_build_id",
            "acquisition_manifest_sha256",
            "acquisition_bundle_sha256",
            "country_decisions_sha256",
            "table_payload_sha256",
            "claim_count",
        ),
        "fixture",
    )
    retained = dict(epoch, schema_version="sead-chronology-claim-bundle.v1", claims=[])
    bounded: dict[str, object] = dict(
        epoch,
        schema_version="sead-chronology-claim-bundle.v2",
        chronology_policy="bounded-v2",
        claims=[],
    )
    source_files = {
        "data/sead/normalized/nordic_temporal_evidence.geojson": json.dumps(
            {"type": "FeatureCollection", "features": []}
        ).encode(),
        "data/sead/normalized/chronology_claims.json": json.dumps(retained).encode(),
        "docs/report/countries/sweden/sweden_land_use_synthesis_v66.csv": b"target_name\n",
    }
    for name, content in source_files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
    monkeypatch.setattr(
        service,
        "PINS",
        {
            name: hashlib.sha256(content).hexdigest()
            for name, content in source_files.items()
        },
    )
    monkeypatch.setattr(
        service, "governed_sead_expected_identity", lambda *args, **kwargs: object()
    )
    monkeypatch.setattr(
        service,
        "read_materialized_sead_full_evidence_admission",
        lambda *args, **kwargs: object(),
    )
    monkeypatch.setattr(
        service, "validate_bounded_chronology_product", lambda *args, **kwargs: None
    )

    def changed_snapshot(
        snapshot: object,
    ) -> tuple[dict[str, object], dict[str, object]]:
        (tmp_path / "data/sead/normalized/chronology_claims.json").write_bytes(
            b"changed"
        )
        return {"claim_bundle_sha256": service._BOUNDED_SHA256}, bounded

    monkeypatch.setattr(service, "build_bounded_chronology_product", changed_snapshot)
    invalid_product = tmp_path / "historical-bounded-product.json"
    invalid_product.write_bytes(b"changed")
    with pytest.raises(ValueError, match="source identity"):
        service.build_sensitivity(
            tmp_path,
            historical_boundary_root=tmp_path,
            retained_bounded_product=invalid_product,
        )
    with pytest.raises(ValueError, match="source identity"):
        service.build_sensitivity(tmp_path, historical_boundary_root=tmp_path)
